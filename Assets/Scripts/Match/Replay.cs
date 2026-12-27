using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Match
{
	/// <summary>
	/// Remembers the last seconds of the bodies near the ball, the stumps and the ball itself, and plays them back in slow motion.
	/// Records after everything has been posed; while it plays, it has the last word on every pose, before the camera looks.
	/// </summary>
	[DefaultExecutionOrder(1050)]
	public class Replay : MonoBehaviour
	{
		private const float Step = 1f / 40f, Keep = 7f;
		private static readonly int Room = Mathf.CeilToInt(Keep / Step);

		private readonly List<Transform> nodes = new List<Transform>();
		private Vector3[][] pos; private Quaternion[][] rot; private float[] time; private Vector3[] ballAt; private bool[] ballOn;
		private int count, next;
		private float nextAt;
		private bool recording;
		private System.Func<Transform> ballNow;

		public bool Playing { get; private set; }
		/// <summary>The ball shown in the replay.</summary>
		public Transform Ball { get; private set; }
		public float Clock { get; private set; }
		private float from, until, rate;
		private readonly List<(Rigidbody rb, bool was)> held = new List<(Rigidbody, bool)>();
		private Vector3[] endPos; private Quaternion[] endRot;

		/// <summary>Starts a new recording. Everything under the bodies' hips is kept, for loose parts only the part itself.</summary>
		public void Begin(IEnumerable<Transform> people, IEnumerable<Transform> parts, System.Func<Transform> ball)
		{
			Stop();
			nodes.Clear(); count = next = 0; nextAt = 0f; ballNow = ball;
			foreach (var p in people)
			{
				if (p == null || !p.gameObject.activeInHierarchy) continue;
				nodes.Add(p);
				foreach (var t in p.GetComponentsInChildren<Transform>()) if (t != p && Bone(t)) nodes.Add(t);
			}
			foreach (var t in parts) if (t != null) nodes.Add(t);
			if (pos == null) { pos = new Vector3[Room][]; rot = new Quaternion[Room][]; time = new float[Room]; ballAt = new Vector3[Room]; ballOn = new bool[Room]; }
			recording = true;
		}

		private static bool Bone(Transform t)
		{
			if (t.name == "Bat") return true;
			for (; t != null; t = t.parent) if (t.name == "Hips") return t.GetComponent<Renderer>() == null; else if (t.name == "Bat") return false;
			return false;
		}

		public void Pause() { recording = false; }

		private void Record()
		{
			if (Time.time < nextAt) return;
			nextAt = Mathf.Max(nextAt + Step, Time.time - Step);
			int i = next, n = nodes.Count;
			if (pos[i] == null || pos[i].Length < n) { pos[i] = new Vector3[n + 64]; rot[i] = new Quaternion[n + 64]; }
			for (int k = 0; k < n; k++) { var t = nodes[k]; if (t == null) continue; t.GetLocalPositionAndRotation(out pos[i][k], out rot[i][k]); }
			time[i] = Time.time;
			var b = ballNow != null ? ballNow() : null;
			ballOn[i] = b != null; if (b != null) ballAt[i] = b.position;
			next = (next + 1) % Room; count = Mathf.Min(count + 1, Room);
		}

		/// <summary>Plays the time between two moments (Time.time values) at a share of real speed.</summary>
		public bool Play(float start, float end, float speed, GameObject ballLike)
		{
			if (count < 10) return false;
			recording = false;
			float first = time[(next - count + Room) % Room], last = time[(next - 1 + Room) % Room];
			from = Mathf.Clamp(start, first, last); until = Mathf.Clamp(end, from, last); rate = speed; Clock = from;
			if (until - from < 0.3f) return false;
			endPos = new Vector3[nodes.Count]; endRot = new Quaternion[nodes.Count];
			for (int k = 0; k < nodes.Count; k++) if (nodes[k] != null) nodes[k].GetLocalPositionAndRotation(out endPos[k], out endRot[k]);
			foreach (var t in nodes) { var rb = t != null ? t.GetComponent<Rigidbody>() : null; if (rb != null) { held.Add((rb, rb.isKinematic)); rb.isKinematic = true; } }
			if (Ball == null)
			{
				Ball = new GameObject("Ball (replay)").transform; Ball.SetParent(transform, false);
				var prefab = Resources.Load<GameObject>("Gear/Ball");
				if (prefab != null)
				{
					var look = Instantiate(prefab, Ball); look.transform.localScale = Vector3.one * 1.12f;
					var m = Resources.Load<Material>("Gear/Ball_red"); foreach (var r in look.GetComponentsInChildren<Renderer>()) if (m != null) r.sharedMaterial = m;
				}
			}
			Playing = true;
			Show();
			return true;
		}

		public void Stop()
		{
			if (!Playing) return;
			Playing = false;
			for (int k = 0; k < nodes.Count && k < endPos.Length; k++) if (nodes[k] != null) nodes[k].SetLocalPositionAndRotation(endPos[k], endRot[k]);
			foreach (var h in held) if (h.rb != null) h.rb.isKinematic = h.was;
			held.Clear();
			if (Ball != null) Ball.gameObject.SetActive(false);
		}

		private void LateUpdate()
		{
			if (recording && Time.deltaTime > 0f) Record();
			if (!Playing) return;
			Clock += Time.deltaTime * rate;
			if (Clock >= until) { Stop(); return; }
			Show();
		}

		private void Show()
		{
			int first = (next - count + Room) % Room, a = first;
			for (int j = 0; j < count - 1; j++) { int i = (first + j) % Room; if (time[i] <= Clock) a = i; else break; }
			int b = (a + 1) % Room; if (b == next) b = a;
			float k = a == b ? 0f : Mathf.InverseLerp(time[a], time[b], Clock);
			for (int n = 0; n < nodes.Count; n++)
			{
				var t = nodes[n]; if (t == null) continue;
				t.SetLocalPositionAndRotation(Vector3.Lerp(pos[a][n], pos[b][n], k), Quaternion.Slerp(rot[a][n], rot[b][n], k));
			}
			bool on = ballOn[a];
			if (Ball.gameObject.activeSelf != on) Ball.gameObject.SetActive(on);
			if (on) { Ball.position = ballOn[b] ? Vector3.Lerp(ballAt[a], ballAt[b], k) : ballAt[a]; Ball.Rotate(new Vector3(1f, 0.2f, 0f), 900f * rate * Time.deltaTime, Space.World); }
		}
	}
}
