using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// The original scene had full-size players, stumps and pitch width, but the pitch itself was only
	/// 8.77 m long (regulation: 20.12 m between the stumps). That made the bowler run almost into the
	/// batsman and the ball arrive in a blink. This tool stretches the pitch to regulation length about its
	/// middle: everything at the bowler's end moves back, everything at the striker's end moves forward,
	/// the pitch strip is stretched, and the pitching (length) zone grows to real yorker..bouncer distances.
	/// </summary>
	public static class RegulationPitchFixer
	{
		private const float Regulation = 20.12f;
		/// <summary>Real distance (m) from the striker's stumps covered by the pitching zone (yorker .. bouncer).</summary>
		private const float ZoneDepth = 13.5f;

		[MenuItem("Cricket Game/Pitch/Preview Regulation Length Fix (dry run)")]
		public static void DryRun() { Run(false); }

		[MenuItem("Cricket Game/Pitch/Apply Regulation Length Fix")]
		public static void Apply() { Run(true); }

		private static void Run(bool apply)
		{
			var log = new StringBuilder();
			Transform bowlStumps = Find("umpire Wicket");
			Transform batStumps = FindPath("CORE/Wicket");
			Transform models = Find("MODELS");
			Transform core = Find("CORE");
			Transform cams = Find("CAMERA");
			if (bowlStumps == null || batStumps == null || models == null || core == null)
			{
				Debug.LogError("RegulationPitchFixer: could not find umpire Wicket / CORE/Wicket / MODELS / CORE");
				return;
			}

			Vector3 a = bowlStumps.position, b = batStumps.position;
			Vector3 fwd = b - a; fwd.y = 0f;
			float len = fwd.magnitude;
			fwd.Normalize();
			if (Mathf.Abs(len - Regulation) < 0.3f)
			{
				Debug.Log($"RegulationPitchFixer: pitch is already {len:F2} m - nothing to do.");
				return;
			}
			Vector3 mid = (a + b) * 0.5f;
			float shift = (Regulation - len) * 0.5f;
			log.AppendLine($"Pitch length {len:F3} -> {Regulation}. Shift each end by {shift:F3} along {fwd}. Middle {mid}");

			if (apply)
			{
				Undo.IncrementCurrentGroup();
				Undo.SetCurrentGroupName("Regulation pitch length");
			}

			// --- 1. Stretch the pitch strip (renderer + collider) about the middle
			Transform pitch = FindPath("MODELS/Pitch");
			if (pitch != null)
			{
				StretchAlong(pitch, fwd, mid, Regulation / len, apply, log);
			}

			// --- 2. Pitching zone: scale about the striker's stumps so it spans 0..ZoneDepth m
			Transform zone = FindPath("MODELS/Pitching Area");
			Vector3 newBat = b + fwd * shift;
			if (zone != null)
			{
				var box = zone.GetComponent<Collider>();
				float oldDepth = box != null ? Vector3.Dot(box.bounds.size, Abs(fwd)) : 4.67f;
				float zoneScale = ZoneDepth / Mathf.Max(0.5f, oldDepth);
				StretchAbout(zone, fwd, b, zoneScale, apply, log);
				MoveBy(zone, fwd * shift, apply, log);
			}
			Transform target = FindPath("CORE/Target");
			if (target != null)
			{
				// keep the target at the same real length: 7 m (good length for pace)
				Vector3 t = newBat - fwd * 7f;
				t.y = target.position.y;
				t += Vector3.Project(target.position - b, Vector3.Cross(Vector3.up, fwd)); // keep its line
				Set(target, t, apply, log);
			}

			// --- 3. Move everything else in the pitch corridor to its end
			foreach (Transform root in new[] { models, core, cams })
			{
				if (root == null) continue;
				foreach (Transform child in root)
				{
					string n = child.name.ToLowerInvariant();
					if (child == pitch || child == zone || child == target) continue;
					if (n.Contains("stadium") || n == "ground" || n.Contains("intro")) continue;
					if (child.GetComponent<RectTransform>() != null) continue;
					MoveGroup(child, a, b, mid, fwd, shift, apply, log);
				}
			}

			File.WriteAllText("Logs/RegulationPitchFix.txt", log.ToString());
			Debug.Log((apply ? "APPLIED" : "DRY RUN") + " regulation pitch fix - see Logs/RegulationPitchFix.txt\n" + log);
			if (apply)
			{
				EditorSceneManager.MarkSceneDirty(bowlStumps.gameObject.scene);
				EditorSceneManager.SaveScene(bowlStumps.gameObject.scene);
			}
		}

		/// <summary>Moves a group to the end it belongs to. Groups spanning both ends are split into children.</summary>
		private static void MoveGroup(Transform t, Vector3 a, Vector3 b, Vector3 mid, Vector3 fwd, float shift, bool apply, StringBuilder log)
		{
			// Decide from the group's own position and its renderers/children
			float min = float.MaxValue, max = float.MinValue;
			bool any = false;
			foreach (Transform c in t.GetComponentsInChildren<Transform>(true))
			{
				float d = Vector3.Dot(c.position - mid, fwd);
				min = Mathf.Min(min, d); max = Mathf.Max(max, d);
				any = true;
			}
			if (!any) return;
			float halfLen = Vector3.Dot(b - a, fwd) * 0.5f;
			bool farAway = Mathf.Abs(Vector3.Dot(t.position - mid, Vector3.Cross(Vector3.up, fwd))) > 25f;
			if (farAway) { log.AppendLine($"  skip (far off the pitch line) {PathOf(t)}"); return; }

			if (max < -0.25f * halfLen)
			{
				MoveBy(t, -fwd * shift, apply, log);                 // bowler's end
			}
			else if (min > 0.25f * halfLen)
			{
				MoveBy(t, fwd * shift, apply, log);                  // striker's end
			}
			else if (t.childCount > 0 && (min < -0.25f * halfLen || max > 0.25f * halfLen))
			{
				// spans the pitch: handle children individually
				foreach (Transform c in t) MoveGroup(c, a, b, mid, fwd, shift, apply, log);
			}
			else
			{
				log.AppendLine($"  keep (middle) {PathOf(t)} d=[{min:F2},{max:F2}]");
			}
		}

		private static void MoveBy(Transform t, Vector3 delta, bool apply, StringBuilder log)
		{
			log.AppendLine($"  move {PathOf(t)} {t.position} -> {t.position + delta}");
			if (!apply) return;
			Undo.RecordObject(t, "Move");
			t.position += delta;
		}

		private static void Set(Transform t, Vector3 p, bool apply, StringBuilder log)
		{
			log.AppendLine($"  set {PathOf(t)} {t.position} -> {p}");
			if (!apply) return;
			Undo.RecordObject(t, "Move");
			t.position = p;
		}

		/// <summary>Scales a transform along a world direction about a world pivot.</summary>
		private static void StretchAbout(Transform t, Vector3 worldDir, Vector3 pivot, float factor, bool apply, StringBuilder log)
		{
			// Find the local axis that lines up with the world direction
			Vector3[] axes = { t.right, t.up, t.forward };
			int best = 0; float bestDot = 0f;
			for (int i = 0; i < 3; i++)
			{
				float d = Mathf.Abs(Vector3.Dot(axes[i], worldDir));
				if (d > bestDot) { bestDot = d; best = i; }
			}
			Vector3 s = t.localScale;
			s[best] *= factor;
			Vector3 along = Vector3.Project(t.position - pivot, worldDir);
			Vector3 p = t.position + along * (factor - 1f);
			log.AppendLine($"  stretch {PathOf(t)} axis {best} x{factor:F3}: scale {t.localScale} -> {s}, pos {t.position} -> {p}");
			if (!apply) return;
			Undo.RecordObject(t, "Stretch");
			t.localScale = s;
			t.position = p;
		}

		private static void StretchAlong(Transform t, Vector3 worldDir, Vector3 pivot, float factor, bool apply, StringBuilder log)
		{
			StretchAbout(t, worldDir, pivot, factor, apply, log);
		}

		private static Vector3 Abs(Vector3 v) => new Vector3(Mathf.Abs(v.x), Mathf.Abs(v.y), Mathf.Abs(v.z));

		private static Transform Find(string name)
		{
			foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None))
				if (t.name == name) return t;
			return null;
		}

		private static Transform FindPath(string path)
		{
			foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None))
				if (PathOf(t) == path) return t;
			return null;
		}

		private static string PathOf(Transform t)
		{
			string p = t.name;
			while (t.parent != null) { t = t.parent; p = t.name + "/" + p; }
			return p;
		}
	}
}
