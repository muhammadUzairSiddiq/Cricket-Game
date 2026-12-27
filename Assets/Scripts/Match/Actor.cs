using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace CricketGame.Match
{
	/// <summary>How somebody stands: every length is a share of the body's own height, so one posture fits all bodies.</summary>
	public struct Posture
	{
		public float Hips;            // height of the hips, 1 = standing straight
		public float Back;            // hips behind the feet
		public float Lean, Turn;      // trunk, degrees: forward, to his right
		public float Wide, Stagger;   // half the distance between the feet; left foot in front (+)
		public float ToesOut, Heel;   // degrees; heel height
		public Vector3 Left, Right;   // hands
		public float Elbow;           // 0 = elbows behind him, 1 = out to the sides

		public static Posture Mix(Posture a, Posture b, float k)
		{
			return new Posture
			{
				Hips = Mathf.Lerp(a.Hips, b.Hips, k), Back = Mathf.Lerp(a.Back, b.Back, k), Lean = Mathf.Lerp(a.Lean, b.Lean, k), Turn = Mathf.Lerp(a.Turn, b.Turn, k),
				Wide = Mathf.Lerp(a.Wide, b.Wide, k), Stagger = Mathf.Lerp(a.Stagger, b.Stagger, k), ToesOut = Mathf.Lerp(a.ToesOut, b.ToesOut, k), Heel = Mathf.Lerp(a.Heel, b.Heel, k),
				Left = Vector3.Lerp(a.Left, b.Left, k), Right = Vector3.Lerp(a.Right, b.Right, k), Elbow = Mathf.Lerp(a.Elbow, b.Elbow, k)
			};
		}

		private static Vector3 V(float x, float y, float z) => new Vector3(x, y, z);
		private static Posture P(float hips, float back, float lean, float wide, float stagger, float toes, float heel, Vector3 l, Vector3 r, float elbow, float turn = 0f)
			=> new Posture { Hips = hips, Back = back, Lean = lean, Turn = turn, Wide = wide, Stagger = stagger, ToesOut = toes, Heel = heel, Left = l, Right = r, Elbow = elbow };

		public static readonly Posture Stand = P(0.985f, 0f, 2f, 0.085f, 0.02f, 12f, 0f, V(-0.155f, 0.485f, 0.035f), V(0.155f, 0.485f, 0.045f), 0.35f);
		public static readonly Posture HandsOnHips = P(0.98f, 0.01f, 2f, 0.11f, -0.03f, 16f, 0f, V(-0.115f, 0.615f, 0.03f), V(0.115f, 0.615f, 0.03f), 1f);
		public static readonly Posture HandsBehind = P(0.985f, 0f, 1f, 0.09f, 0f, 14f, 0f, V(-0.03f, 0.545f, -0.10f), V(0.03f, 0.53f, -0.115f), 0.6f);
		public static readonly Posture Watching = P(0.90f, 0.09f, 38f, 0.14f, 0.02f, 14f, 0f, V(-0.12f, 0.34f, 0.10f), V(0.12f, 0.34f, 0.10f), 0.6f);
		public static readonly Posture Ready = P(0.80f, 0.10f, 42f, 0.16f, 0.03f, 14f, 0.008f, V(-0.10f, 0.33f, 0.25f), V(0.10f, 0.33f, 0.25f), 0.6f);
		public static readonly Posture Crouch = P(0.36f, 0.06f, 34f, 0.16f, 0.02f, 26f, 0.035f, V(-0.045f, 0.17f, 0.25f), V(0.045f, 0.17f, 0.25f), 0.8f);
		public static readonly Posture HalfUp = P(0.70f, 0.09f, 36f, 0.17f, 0.03f, 18f, 0.01f, V(-0.05f, 0.38f, 0.27f), V(0.05f, 0.38f, 0.27f), 0.7f);
		public static readonly Posture PickUp = P(0.55f, 0.10f, 72f, 0.13f, 0.13f, 10f, 0.02f, V(-0.05f, 0.08f, 0.24f), V(0.07f, 0.05f, 0.26f), 0.4f);
		public static readonly Posture ThrowBack = P(0.93f, -0.03f, -6f, 0.13f, 0.16f, 20f, 0.01f, V(-0.16f, 0.80f, 0.27f), V(0.24f, 0.93f, -0.20f), 0.9f, 48f);
		public static readonly Posture ThrowOut = P(0.93f, 0.02f, 24f, 0.12f, 0.20f, 12f, 0.02f, V(-0.13f, 0.60f, -0.06f), V(0.02f, 0.88f, 0.36f), 0.7f, -38f);
		public static readonly Posture CatchLow = P(0.72f, 0.07f, 30f, 0.14f, 0.05f, 14f, 0.01f, V(-0.035f, 0.52f, 0.25f), V(0.035f, 0.52f, 0.25f), 0.5f);
		public static readonly Posture ArmsUp = P(1f, 0f, -4f, 0.12f, 0f, 14f, 0f, V(-0.16f, 1.20f, 0.05f), V(0.16f, 1.20f, 0.05f), 1f);
		public static readonly Posture Out = P(1f, 0f, 0f, 0.09f, 0f, 14f, 0f, V(-0.155f, 0.485f, 0.035f), V(0.11f, 1.20f, 0.16f), 0.7f);
		public static readonly Posture Wide1 = P(1f, 0f, 0f, 0.09f, 0f, 14f, 0f, V(-0.46f, 0.86f, 0.03f), V(0.46f, 0.86f, 0.03f), 0.4f);
		public static readonly Posture NoBall = P(1f, 0f, 0f, 0.09f, 0f, 14f, 0f, V(-0.155f, 0.485f, 0.035f), V(0.46f, 0.86f, 0.05f), 0.4f);
		public static readonly Posture FourIn = P(1f, 0f, 2f, 0.09f, 0f, 14f, 0f, V(-0.155f, 0.485f, 0.035f), V(-0.10f, 0.72f, 0.33f), 0.6f, -16f);
		public static readonly Posture FourOut = P(1f, 0f, 2f, 0.09f, 0f, 14f, 0f, V(-0.155f, 0.485f, 0.035f), V(0.36f, 0.74f, 0.25f), 0.6f, 14f);
		public static readonly Posture HeadInHands = P(0.95f, 0.01f, 14f, 0.10f, 0f, 14f, 0f, V(-0.075f, 0.93f, 0.10f), V(0.075f, 0.93f, 0.10f), 1f);
		/// <summary>Runner waiting for the ball, bat in the right hand, its toe on the grass.</summary>
		public static readonly Posture Partner = P(0.975f, 0.01f, 8f, 0.10f, 0.05f, 16f, 0f, V(-0.12f, 0.60f, 0.05f), V(0.17f, 0.50f, 0.15f), 0.5f);
		public static readonly Posture BackingUp = P(0.86f, 0.06f, 30f, 0.13f, 0.15f, 10f, 0.02f, V(-0.13f, 0.52f, 0.14f), V(0.16f, 0.42f, 0.14f), 0.4f);
	}

	/// <summary>
	/// Moves and poses a body on the field: recorded walk, jog and run (Resources/Motion/cycles.txt, made by Tools/Blender/move_cycles.py)
	/// driven by the ground really covered, so feet never skate, and standing postures (fielder, crouched keeper, umpire's signals,
	/// waiting runner) worked out from hands, feet and hips. Works on every body, as all share one skeleton.
	/// </summary>
	[DefaultExecutionOrder(200)]
	public class Actor : MonoBehaviour
	{
		private const int Hips = 0, Spine = 1, Spine1 = 2, Spine2 = 3, Neck = 4, Head = 5, L = 6, R = 14; // limb order: Shoulder Arm ForeArm Hand UpLeg Leg Foot ToeBase
		private static readonly int[] Parent = { -1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 0, 10, 11, 12, 3, 14, 15, 16, 0, 18, 19, 20 };
		private const int Bones = 22;

		private class Cycle { public float Stride, Seconds; public Vector3[] Move; public Quaternion[,] Turn; public float Speed => Stride / Seconds; }
		private static Cycle[] cycles;
		private static string[] boneNames;

		private readonly Transform[] bone = new Transform[Bones];
		private readonly Quaternion[] rest = new Quaternion[Bones], turn = new Quaternion[Bones], stand = new Quaternion[Bones];
		private readonly Vector3[] at = new Vector3[Bones];   // rest places in the body's own space
		private Quaternion armature = Quaternion.identity;
		private Transform bat, batSweet; private Vector3 batToe; private Quaternion batRest;
		private float height = 1.7f, seed;
		private Renderer probe;
		private bool ok;

		/// <summary>0 = the clips own the body, 1 = this class does.</summary>
		public float Own = 1f;
		private float ownNow = 1f;
		public Vector3? LookPoint;
		public Transform LookAt;
		/// <summary>Both hands go to this place (a catch, the keeper's gloves).</summary>
		public Vector3? HandsTo; private float handsWeight; private Vector3 handsAt;
		private Posture now = Posture.Stand, goal = Posture.Stand; private float ease = 0.25f;

		// walking
		private Vector3 from, to; private float moveStart, moveTime = -1f, phase, speedNow; private Quaternion faceTo; private bool facing;
		public bool Moving => moveTime > 0f;
		public Transform RightHand => bone[R + 3];
		public float Speed => speedNow;
		private readonly List<(float at, Posture p, float ease)> script = new List<(float, Posture, float)>();
		private float scriptStart;

		public static Actor On(GameObject go)
		{
			var a = go.GetComponent<Actor>();
			return a != null ? a : go.AddComponent<Actor>();
		}

		private void Awake()
		{
			Load();
			seed = UnityEngine.Random.value * 40f;
			var all = new Dictionary<string, Transform>();
			foreach (var t in GetComponentsInChildren<Transform>(true)) if (!all.ContainsKey(t.name)) all[t.name] = t;
			for (int i = 0; i < Bones; i++)
			{
				if (!all.TryGetValue(boneNames[i], out bone[i])) { Debug.LogError("[Actor] " + name + " has no bone " + boneNames[i]); enabled = false; return; }
				turn[i] = stand[i] = Quaternion.identity;
			}
			foreach (var n in new[] { "LeftEye", "RightEye" }) if (all.TryGetValue(n, out var eye)) eyes.Add((eye, eye.localPosition, eye.localRotation));
			var src = bone[Hips];
			armature = Rot(src.parent);
			for (int i = 0; i < Bones; i++) { rest[i] = Rot(bone[i]); at[i] = transform.InverseTransformPoint(bone[i].position); }
			height = at[Head].y;
			if (all.TryGetValue("BatSweetSpot", out batSweet) && batSweet.parent != null)
			{
				bat = batSweet.parent; batRest = bat.localRotation;
				Vector3 s = batSweet.localPosition, a = new Vector3(Mathf.Abs(s.x), Mathf.Abs(s.y), Mathf.Abs(s.z));
				batToe = a.x > a.y && a.x > a.z ? new Vector3(Mathf.Sign(s.x), 0, 0) : a.y > a.z ? new Vector3(0, Mathf.Sign(s.y), 0) : new Vector3(0, 0, Mathf.Sign(s.z));
			}
			foreach (var r in GetComponentsInChildren<SkinnedMeshRenderer>(true)) if (r.name.Contains("_Jersey")) { probe = r; break; }
			faceTo = transform.rotation;
			ok = true;
		}

		private Quaternion Rot(Transform t)
		{
			var q = Quaternion.identity;
			for (; t != null && t != transform; t = t.parent) q = t.localRotation * q;
			return q;
		}

		private static void Load()
		{
			if (cycles != null) return;
			var text = Resources.Load<TextAsset>("Motion/cycles").text.Split('\n');
			var head = text[0].Trim().Split(' ');
			int n = int.Parse(head[0]);
			boneNames = new string[Bones];
			Array.Copy(head, 1, boneNames, 0, Bones);
			var list = new List<Cycle>();
			for (int line = 1; line + n < text.Length; line += n + 1)
			{
				var h = text[line].Split(' ');
				var c = new Cycle { Stride = F(h[1]), Seconds = F(h[2]), Move = new Vector3[n], Turn = new Quaternion[n, Bones] };
				for (int i = 0; i < n; i++)
				{
					var v = text[line + 1 + i].Split(' ');
					c.Move[i] = new Vector3(F(v[0]), F(v[1]), F(v[2]));
					for (int b = 0; b < Bones; b++) c.Turn[i, b] = new Quaternion(F(v[3 + b * 4]), F(v[4 + b * 4]), F(v[5 + b * 4]), F(v[6 + b * 4])).normalized;
				}
				list.Add(c);
			}
			cycles = list.ToArray();
		}
		private static float F(string s) => float.Parse(s, NumberStyles.Float, CultureInfo.InvariantCulture);

		// ------------------------------------------------------------------ orders
		public void Hold(Posture p, float seconds = 0.25f) { script.Clear(); goal = p; ease = Mathf.Max(0.01f, seconds * 0.4f); }
		public void HoldNow(Posture p) { script.Clear(); goal = now = p; }

		/// <summary>Postures one after the other: seconds from now, posture, seconds to get into it.</summary>
		public void Do(params (float at, Posture p, float ease)[] steps) { script.Clear(); script.AddRange(steps); scriptStart = Time.time; }

		public void PlaceAt(Vector3 p, Vector3 lookAt)
		{
			moveTime = -1f; speedNow = 0f; script.Clear(); HandsTo = null; handsWeight = 0f;
			transform.position = p;
			Face(lookAt, true);
		}

		public void Face(Vector3 point, bool atOnce = false)
		{
			Vector3 d = point - transform.position; d.y = 0f;
			if (d.sqrMagnitude < 1e-4f) return;
			faceTo = Quaternion.LookRotation(d); facing = true;
			if (atOnce) transform.rotation = faceTo;
		}

		/// <summary>Goes to a place and is there after this many seconds: gets going, holds the pace, pulls up.</summary>
		public void MoveTo(Vector3 p, float seconds)
		{
			from = transform.position; to = p; to.y = from.y;
			if ((to - from).magnitude < 0.05f) { moveTime = -1f; return; }
			moveStart = Time.time; moveTime = Mathf.Max(0.1f, seconds); facing = false;
		}
		public void Stop() { moveTime = -1f; }

		/// <summary>Gives the body back to its clips at once.</summary>
		public void Release() { Own = ownNow = 0f; facing = false; speedNow = 0f; script.Clear(); HandsTo = null; handsWeight = 0f; }

		// share of the way after a share of the time: speeds up over the first part, slows over the last
		private const float Up = 0.24f, Down = 0.16f;
		private static float Way(float u)
		{
			const float v = 1f / (1f - 0.5f * Up - 0.5f * Down);
			if (u <= 0f) return 0f; if (u >= 1f) return 1f;
			if (u < Up) return v * u * u / (2f * Up);
			if (u < 1f - Down) return v * (u - Up * 0.5f);
			float r = 1f - u; return 1f - v * r * r / (2f * Down);
		}

		private void Update()
		{
			float dt = Time.deltaTime;
			if (!ok || dt <= 0f) return;
			ownNow = Mathf.MoveTowards(ownNow, Own, dt * 5f);
			while (script.Count > 0 && Time.time - scriptStart >= script[0].at) { goal = script[0].p; ease = Mathf.Max(0.01f, script[0].ease * 0.4f); script.RemoveAt(0); }
			now = Posture.Mix(now, goal, 1f - Mathf.Exp(-dt / ease));
			handsWeight = Mathf.MoveTowards(handsWeight, HandsTo.HasValue ? 1f : 0f, dt * 5f);
			if (HandsTo.HasValue) handsAt = handsWeight < 0.05f ? HandsTo.Value : Vector3.Lerp(handsAt, HandsTo.Value, 1f - Mathf.Exp(-dt * 25f));

			float v = 0f;
			if (moveTime > 0f)
			{
				float u = (Time.time - moveStart) / moveTime;
				Vector3 p = Vector3.Lerp(from, to, Way(u));
				Vector3 step = p - transform.position; step.y = 0f;
				v = step.magnitude / dt;
				p.y = transform.position.y;
				transform.position = p;
				if (step.sqrMagnitude > 1e-7f) faceTo = Quaternion.LookRotation(step);
				facing = true;
				if (u >= 1f) moveTime = -1f;
			}
			speedNow = Mathf.Lerp(speedNow, v, 1f - Mathf.Exp(-dt * 10f));
			if (facing) transform.rotation = Quaternion.Slerp(transform.rotation, faceTo, 1f - Mathf.Exp(-dt * 9f));
		}

		// ------------------------------------------------------------------ the pose
		private readonly List<(Transform t, Vector3 p, Quaternion q)> eyes = new List<(Transform, Vector3, Quaternion)>();

		private void LateUpdate()
		{
			// the clips were made on another head and push the eyeballs out of the lids
			foreach (var e in eyes) e.t.SetLocalPositionAndRotation(e.p, e.q);
			if (!ok || ownNow <= 0.001f) return;
			float scale = Mathf.Abs(transform.lossyScale.y);
			float going = Mathf.SmoothStep(0f, 1f, speedNow / 0.9f);
			Vector3 cycleHips = Vector3.zero;
			if (speedNow > 0.02f) cycleHips = Walk(speedNow / scale, Time.deltaTime);
			if (probe != null && !probe.isVisible && Time.frameCount % 6 != 0) return; // nobody is looking
			Vector3 hips = Stance(going < 0.999f);
			for (int i = 0; i < Bones; i++) stand[i] = going > 0f ? Quaternion.Slerp(stand[i], turn[i], going) : stand[i];
			hips = Vector3.Lerp(hips, cycleHips, going);
			if (handsWeight > 0.001f) ReachHands(hips);
			Turn2Look();
			Write(hips);
		}

		private Vector3 Walk(float v, float dt)
		{
			int a = 0; while (a < cycles.Length - 2 && v > cycles[a + 1].Speed) a++;
			var A = cycles[a]; var B = cycles[a + 1];
			float k = Mathf.Clamp01(Mathf.InverseLerp(A.Speed, B.Speed, v)), leg = at[Hips].y;
			float stride = Mathf.Lerp(A.Stride, B.Stride, k) * leg;
			// slower than a walk or faster than the run: the steps get shorter or longer as well as slower or quicker
			float most = cycles[cycles.Length - 1].Speed; if (v < A.Speed) stride *= Mathf.Lerp(0.45f, 1f, v / A.Speed); else if (v > most) stride *= Mathf.Min(1.2f, v / most);
			phase = Mathf.Repeat(phase + v * dt / stride, 1f);
			int n = A.Move.Length; float x = phase * n; int i = (int)x % n, j = (i + 1) % n; float f = x - Mathf.Floor(x);
			for (int b = 0; b < Bones; b++)
				turn[b] = Quaternion.Slerp(Quaternion.Slerp(A.Turn[i, b], A.Turn[j, b], f), Quaternion.Slerp(B.Turn[i, b], B.Turn[j, b], f), k);
			return Vector3.Lerp(Vector3.Lerp(A.Move[i], A.Move[j], f), Vector3.Lerp(B.Move[i], B.Move[j], f), k) * leg;
		}

		/// <summary>Works out the standing pose into <see cref="stand"/>; returns where the hips are.</summary>
		private Vector3 Stance(bool needed)
		{
			var p = now;
			if (!needed) return at[Hips];
			float t = Time.time + seed;
			float breath = Mathf.Sin(t * 1.7f), sway = Mathf.Sin(t * 0.53f) + 0.5f * Mathf.Sin(t * 0.91f + 2f);
			float lean = p.Lean + breath * 0.7f;
			Vector3 hips = new Vector3(sway * 0.008f, at[Hips].y * p.Hips + breath * 0.0015f, at[Hips].z - p.Back * height + sway * 0.004f);
			Quaternion Trunk(float share) => Quaternion.Euler(lean * share, p.Turn * share, 0f);
			stand[Hips] = Quaternion.Euler(lean * 0.42f, p.Turn * 0.3f, 0f);
			stand[Spine] = Trunk(0.62f); stand[Spine1] = Trunk(0.82f); stand[Spine2] = Trunk(1f);
			stand[Neck] = Trunk(0.55f); stand[Head] = Trunk(0.2f);
			for (int s = 0; s < 2; s++)
			{
				int o = s == 0 ? L : R; float x = s == 0 ? -1f : 1f;
				// leg
				Vector3 hip = hips + stand[Hips] * (at[o + 4] - at[Hips]);
				Quaternion foot = Quaternion.Euler(0f, x * p.ToesOut, 0f);
				Vector3 ankle = new Vector3(x * p.Wide * height, at[o + 6].y + p.Heel * height, at[Hips].z - 0.04f + (s == 0 ? p.Stagger : -p.Stagger) * height * 0.5f);
				Vector3 knee = foot * Vector3.forward + new Vector3(x * 0.12f, 0f, 0f);
				Limb(o + 4, o + 5, o + 6, hip, ankle, knee);
				float heel = Mathf.Asin(Mathf.Clamp(p.Heel * height / 0.17f, 0f, 0.8f)) * Mathf.Rad2Deg;
				stand[o + 6] = foot * Quaternion.Euler(heel, 0f, 0f); stand[o + 7] = foot;
				// arm
				Vector3 hand = (s == 0 ? p.Left : p.Right) * height + new Vector3(sway * 0.004f, breath * 0.002f, 0f);
				Arm(o, hips, hand, x, p.Elbow);
			}
			return hips;
		}

		private Vector3 Chest(Vector3 hips) => hips + stand[Hips] * (at[Spine] - at[Hips]) + stand[Spine] * (at[Spine1] - at[Spine]) + stand[Spine1] * (at[Spine2] - at[Spine1]);

		private void Arm(int o, Vector3 hips, Vector3 hand, float x, float elbow)
		{
			Vector3 socket = Chest(hips) + stand[Spine2] * (at[o] - at[Spine2]);
			Vector3 dir = Quaternion.Inverse(stand[Spine2]) * (hand - socket);
			// the shoulder lifts with a raised arm
			float lift = Mathf.Clamp(dir.y / (0.4f * height), -0.2f, 1f) * 24f;
			stand[o] = stand[Spine2] * Quaternion.Euler(0f, 0f, x * lift);
			Vector3 arm = socket + stand[o] * (at[o + 1] - at[o]);
			Vector3 pole = stand[Spine2] * new Vector3(x * Mathf.Lerp(0.15f, 1.1f, elbow), -0.55f, -Mathf.Lerp(1f, 0.25f, elbow));
			Limb(o + 1, o + 2, o + 3, arm, hand, pole);
			stand[o + 3] = stand[o + 2];
		}

		/// <summary>Two bones from a to c with the middle joint towards the pole. Writes both turns.</summary>
		private void Limb(int a, int b, int c, Vector3 start, Vector3 end, Vector3 pole)
		{
			Vector3 r1 = at[b] - at[a], r2 = at[c] - at[b];
			float l1 = r1.magnitude, l2 = r2.magnitude;
			Vector3 d = end - start; float len = Mathf.Clamp(d.magnitude, Mathf.Abs(l1 - l2) + 0.03f, (l1 + l2) * 0.998f);
			Vector3 dir = d.sqrMagnitude > 1e-6f ? d.normalized : Vector3.down;
			Vector3 bend = (pole - dir * Vector3.Dot(pole, dir)).normalized;
			float cos = Mathf.Clamp((l1 * l1 + len * len - l2 * l2) / (2f * l1 * len), -1f, 1f), sin = Mathf.Sqrt(1f - cos * cos);
			Vector3 mid = start + dir * (l1 * cos) + bend * (l1 * sin), tip = start + dir * len;
			// the plane the joint folds in, at rest and now
			Vector3 n0 = Vector3.Cross(r1, r2); if (n0.sqrMagnitude < 1e-7f) n0 = Vector3.right; if (a % 8 == 2) { n0 = Vector3.Cross(r1, Vector3.back); }
			Vector3 n = Vector3.Cross(dir, -bend);
			stand[a] = Quaternion.LookRotation(mid - start, n) * Quaternion.Inverse(Quaternion.LookRotation(r1, n0));
			stand[b] = Quaternion.LookRotation(tip - mid, n) * Quaternion.Inverse(Quaternion.LookRotation(r2, n0));
		}

		private void ReachHands(Vector3 hips)
		{
			Vector3 goalAt = transform.InverseTransformPoint(handsAt);
			for (int s = 0; s < 2; s++)
			{
				int o = s == 0 ? L : R; float x = s == 0 ? -1f : 1f;
				Quaternion q0 = stand[o], q1 = stand[o + 1], q2 = stand[o + 2], q3 = stand[o + 3];
				Arm(o, hips, goalAt + new Vector3(x * 0.05f, -0.03f, -0.07f), x, 0.5f);
				stand[o] = Quaternion.Slerp(q0, stand[o], handsWeight); stand[o + 1] = Quaternion.Slerp(q1, stand[o + 1], handsWeight);
				stand[o + 2] = Quaternion.Slerp(q2, stand[o + 2], handsWeight); stand[o + 3] = Quaternion.Slerp(q3, stand[o + 3], handsWeight);
			}
		}

		private Quaternion headTurn = Quaternion.identity;
		private void Turn2Look()
		{
			Quaternion want = Quaternion.identity;
			Vector3? p = LookAt != null ? LookAt.position : LookPoint;
			if (p.HasValue)
			{
				Vector3 d = transform.InverseTransformPoint(p.Value) - at[Head];
				if (d.sqrMagnitude > 0.05f && d.z > -0.3f * d.magnitude)
				{
					float yaw = Mathf.Clamp(Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg, -65f, 65f), pitch = Mathf.Clamp(-Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg, -50f, 35f);
					want = Quaternion.Euler(pitch, yaw, 0f);
					headTurn = Quaternion.Slerp(headTurn, want, 1f - Mathf.Exp(-Time.deltaTime * 9f));
					Quaternion back = stand[Spine2];
					Quaternion head = Quaternion.RotateTowards(back, headTurn, 78f);
					stand[Head] = head; stand[Neck] = Quaternion.Slerp(back, head, 0.45f);
					return;
				}
			}
			headTurn = Quaternion.Slerp(headTurn, stand[Head], 1f - Mathf.Exp(-Time.deltaTime * 6f));
		}

		private void Write(Vector3 hips)
		{
			float w = ownNow;
			Vector3 hw = transform.TransformPoint(hips);
			bone[Hips].position = w >= 0.999f ? hw : Vector3.Lerp(bone[Hips].position, hw, w);
			for (int i = 0; i < Bones; i++)
			{
				Quaternion up = i == 0 ? armature : stand[Parent[i]] * rest[Parent[i]];
				Quaternion q = Quaternion.Inverse(up) * (stand[i] * rest[i]);
				bone[i].localRotation = w >= 0.999f ? q : Quaternion.Slerp(bone[i].localRotation, q, w);
			}
			if (bat == null) return;
			// the bat hangs from the right hand, toe forward and down
			Quaternion hand = stand[R + 3] * rest[R + 3];
			Vector3 toe = Vector3.Slerp(new Vector3(0.10f, -0.93f, 0.34f), new Vector3(0.12f, -0.25f, 0.95f), Mathf.Clamp01(speedNow / 3f));
			Quaternion have = hand * batRest;
			Quaternion b = Quaternion.Inverse(hand) * (Quaternion.FromToRotation(have * batToe, toe) * have);
			bat.localRotation = w >= 0.999f ? b : Quaternion.Slerp(bat.localRotation, b, w);
		}
	}
}
