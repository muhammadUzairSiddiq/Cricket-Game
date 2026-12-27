using UnityEngine;
using UnityEngine.Rendering;
using CricketGame.Gameplay;

namespace CricketGame.Batting
{
	/// <summary>Puts the bat and ball models of Resources/Gear (made by GearInstaller) on the players and on the live ball.</summary>
	public static class GearLook
	{
		private const float Toe = 0.70f, Front = 0.015f; // metres from the hands to the toe, and the blade in front of the handle (as in Tools/Blender/shots_v2)
		private const float OldSweet = 0.56f;            // where the model's BatSweetSpot marker lies

		/// <summary>Swaps the bat in the batter's hands.</summary>
		public static void Bat(Transform batter, string look, bool mirrored)
		{
			var prefab = Resources.Load<GameObject>("Gear/Bat");
			var mat = Resources.Load<Material>("Gear/Bat_" + look);
			Transform sweet = Find(batter, "BatSweetSpot");
			if (prefab == null || mat == null || sweet == null || sweet.parent == null) return;
			Transform old = sweet.parent;
			Transform own = old.Find("Bat (own)");
			if (own == null)
			{
				own = Object.Instantiate(prefab, old).transform;
				own.name = "Bat (own)";
				// the sweet spot lies far along the blade and a little in front of its face: that gives both directions
				Vector3 s = sweet.localPosition;
				float unit = s.magnitude / OldSweet;
				Vector3 toe = Main(s), face = Main(s - Vector3.Scale(s, Abs(toe)));
				own.localRotation = Quaternion.LookRotation(face, -toe);
				own.localPosition = (toe * Toe + face * Front) * unit;
				own.localScale = Vector3.one * unit;
				var r = old.GetComponent<Renderer>();
				if (r != null) r.enabled = false;
			}
			// a left-hander is the right-handed model mirrored; turn the lettering back
			Vector3 k = own.localScale; k.x = Mathf.Abs(k.x) * (mirrored ? -1f : 1f); own.localScale = k;
			foreach (var r in own.GetComponentsInChildren<Renderer>(true)) r.sharedMaterial = mat;
		}

		/// <summary>Always the red leather ball, scuffed late in a long innings.</summary>
		public static string BallFor(int over) => over >= 8 ? "worn" : "red";

		public static int Over;

		/// <summary>Shows the detailed ball in place of the plain one. Physics and size stay.</summary>
		public static void Ball(GameObject ball)
		{
			if (ball == null) return;
			var mat = Resources.Load<Material>("Gear/Ball_" + BallFor(Over));
			Transform own = ball.transform.Find("Ball (own)");
			if (own == null)
			{
				var prefab = Resources.Load<GameObject>("Gear/Ball");
				MeshRenderer old = ball.GetComponentInChildren<MeshRenderer>();
				if (prefab == null || mat == null || old == null) return;
				var mesh = old.GetComponent<MeshFilter>();
				if (mesh == null || mesh.sharedMesh == null) return;
				own = Object.Instantiate(prefab, ball.transform).transform;
				own.name = "Ball (own)";
				own.gameObject.layer = ball.layer;
				Vector3 e = Vector3.Scale(mesh.sharedMesh.bounds.extents, Abs(old.transform.lossyScale));
				float want = Mathf.Max(e.x, e.y, e.z), parent = Mathf.Max(0.0001f, Mathf.Abs(ball.transform.lossyScale.x));
				own.localRotation = Quaternion.identity;
				own.position = old.transform.TransformPoint(mesh.sharedMesh.bounds.center);
				own.localScale = Vector3.one * (want / 0.036f / parent);
				foreach (var r in ball.GetComponentsInChildren<MeshRenderer>()) if (!r.transform.IsChildOf(own)) r.enabled = false;
			}
			if (mat == null) return;
			foreach (var r in own.GetComponentsInChildren<Renderer>(true)) { r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.On; }
		}

		private static Vector3 Abs(Vector3 v) => new Vector3(Mathf.Abs(v.x), Mathf.Abs(v.y), Mathf.Abs(v.z));

		/// <summary>The axis (with its sign) a vector mostly points along.</summary>
		public static Vector3 Main(Vector3 v)
		{
			Vector3 a = Abs(v);
			if (a.x >= a.y && a.x >= a.z) return new Vector3(Mathf.Sign(v.x), 0f, 0f);
			return a.y >= a.z ? new Vector3(0f, Mathf.Sign(v.y), 0f) : new Vector3(0f, 0f, Mathf.Sign(v.z));
		}

		private static Transform Find(Transform t, string name)
		{
			if (t.name == name) return t;
			foreach (Transform c in t) { var r = Find(c, name); if (r != null) return r; }
			return null;
		}
	}
}
