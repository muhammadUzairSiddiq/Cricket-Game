using System;
using System.Collections.Generic;
using UnityEngine;
using CricketGame.Match;

namespace CricketGame.Batting
{
	/// <summary>
	/// Plays the batter's clips so that the bat meets the ball at the right moment and place.
	/// Local space: +x off side, +z towards the bowler. Left-handers are mirrored with a negative x scale.
	/// </summary>
	public class BatsmanRig : MonoBehaviour
	{
		public TextAsset clipInfo;

		[Serializable] private class ClipFile { public List<ClipEntry> clips; }
		[Serializable] private class ClipEntry { public string name; public float contactTime, touch = 1f; public int contactFrame; public int endFrame; public int fps; public Vector3 sweetSpot; }

		/// <summary>Matches the bowlers' prefab scale.</summary>
		public const float BodyScale = 0.9f;
		private const float DownSwing = 0.26f; // clip seconds of swing shown before contact
		private const float MaxSlide = 0.28f;  // metres the feet may still move once the swing has started

		private Animation anim;
		private readonly Dictionary<string, ClipEntry> info = new Dictionary<string, ClipEntry>();
		private Vector3 home, slideTarget;
		private float slideSpeed;
		private Vector3 offDir, upPitch;
		private string playing = "";
		private float returnAt = -1f;

		public bool LeftHanded { get; private set; }
		/// <summary>Which bat he holds; set before TakeGuard.</summary>
		public string BatLook = "club";
		public Vector3 Home => home;

		private void Awake()
		{
			anim = GetComponent<Animation>();
			if (clipInfo != null)
			{
				var f = JsonUtility.FromJson<ClipFile>(clipInfo.text);
				if (f != null && f.clips != null) foreach (var c in f.clips) info[c.name] = c;
			}
			FindBones();
		}

		/// <summary>Whose body this is (card id), or empty for the shared one.</summary>
		public string Who = "";

		/// <summary>The body of this batter if he has his own, else the shared one.</summary>
		public static BatsmanRig Spawn(Transform parent, string card = "")
		{
			var own = string.IsNullOrEmpty(card) ? null : Resources.Load<GameObject>("Players/" + card);
			var prefab = own != null ? own : Resources.Load<GameObject>("Players/bat_clubbat");
			if (prefab == null) prefab = Resources.Load<GameObject>("Players/Batsman");
			if (prefab == null) { Debug.LogError("[BatsmanRig] Resources/Players/Batsman is missing. Run Cricket Game > Rebuild Batsman Prefab."); return null; }
			var go = Instantiate(prefab, parent);
			go.name = "Batsman";
			var rig = go.GetComponent<BatsmanRig>();
			rig.Who = card;
			rig.Body = Actor.On(go); // reads the rest pose before the first clip plays
			rig.Body.Release();
			rig.Calibrate();
			return rig;
		}

		/// <summary>Every body is built a little differently: measure where his own blade is at the contact of each stroke.</summary>
		private void Calibrate()
		{
			if (anim == null || sweetSpot == null) return;
			foreach (var c in info.Values)
			{
				if (c.contactFrame < 0 || c.touch < 0.5f || anim[c.name] == null) continue;
				anim.Stop(); anim.Play(c.name); anim[c.name].time = c.contactTime; anim.Sample();
				c.sweetSpot = transform.InverseTransformPoint(sweetSpot.position);
			}
			anim.Stop(); playing = "";
		}

		/// <summary>Runs him between the wickets; the clips own the body until <see cref="HandOver"/>.</summary>
		public Actor Body { get; private set; }

		/// <summary>The stroke is over and he sets off: from now on <see cref="Body"/> moves him, until he takes guard again.</summary>
		public void HandOver()
		{
			if (Body == null) return;
			swingEnd = -1f; returnAt = -1f; fix = Vector3.zero;
			enabled = false;
			Body.HoldNow(Posture.BackingUp); Body.LookAt = LookAt; Body.Own = 1f;
		}

		/// <summary>His helmet, or the head if he wears none: what a camera at his eyes must not see.</summary>
		public Transform HeadBone => head;

		public void TakeGuard(Ground g, bool leftHanded, float sideShift = 0f)
		{
			if (Body != null) { Body.Stop(); Body.Release(); }
			enabled = true;
			LeftHanded = leftHanded;
			offDir = leftHanded ? g.Right : -g.Right;
			upPitch = -g.Forward;
			Vector3 p = g.Striker + upPitch * 1.0f - offDir * 0.42f + offDir * sideShift;
			p.y = g.Y;
			home = slideTarget = p;
			transform.SetPositionAndRotation(p, Quaternion.LookRotation(upPitch, Vector3.up));
			transform.localScale = new Vector3(leftHanded ? -BodyScale : BodyScale, BodyScale, BodyScale);
			returnAt = -1f; swingEnd = -1f; readClip = null; fix = Vector3.zero;
			GearLook.Bat(transform, BatLook, leftHanded);
			Play("Idle_Stance", 0f, 1f, 0f);
		}

		/// <summary>
		/// The batter picks up the length: he strides forward or goes back before the shot is chosen, and moves
		/// to the line of the ball while his feet are in the air. Uses Press_Front / Press_Back when the model has them.
		/// </summary>
		public void Read(float lengthM, Vector3 expected, float timeToBall)
		{
			if (readClip != null || swingEnd > 0f) return;
			readClip = lengthM > 7f ? "Press_Back" : "Press_Front";
			float line = Vector3.Dot(expected - home, offDir) - 0.35f * BodyScale; // bat hangs this far outside the feet
			readShift = Mathf.Clamp(line, -0.38f, 0.38f);
			slideTarget = home + offDir * readShift;
			slideSpeed = Mathf.Clamp(Mathf.Abs(readShift) / Mathf.Max(0.12f, timeToBall * 0.75f), 0.4f, 1.8f);
			if (info.TryGetValue(readClip, out var c))
			{
				float len = Mathf.Max(0.1f, c.endFrame / (float)Mathf.Max(1, c.fps));
				Play(readClip, 0f, Mathf.Clamp(len / Mathf.Max(0.12f, timeToBall * 0.7f), 0.6f, 2.2f), 0.12f);
			}
		}

		private string readClip;
		private float readShift;

		/// <summary>The head follows this until it is null.</summary>
		public Transform LookAt;

		public void Shuffle(Ground g, float sideShift)
		{
			Vector3 p = g.Striker + upPitch * 1.0f - offDir * 0.42f + offDir * sideShift;
			p.y = g.Y;
			slideTarget = home = p;
			slideSpeed = 3f;
		}

		public void Backlift() { if (info.ContainsKey("Trigger")) Play("Trigger", 0f, 1f, 0.15f); else Play("Backlift", 0f, 1.4f, 0.12f); }

		/// <summary>
		/// Looks along the path the ball will take for the moment and the stroke where the bat meets it most naturally: as near as
		/// possible to where the clip swings its sweet spot. The arms only have to make up what is left.
		/// </summary>
		public string Choose(IList<string> clips, BallFlight ball, float planeTime, out float at)
		{
			string best = null; float least = float.MaxValue; at = planeTime;
			float first = ball.Clock + 0.05f;
			for (int k = 0; k < clips.Count; k++)
			{
				if (!info.TryGetValue(clips[k], out var c) || c.contactFrame < 0) continue;
				Vector3 s = c.sweetSpot * BodyScale;
				float bias = k * 0.05f + (k > 0 ? 0.06f : 0f);              // the stroke he asked for, unless the ball makes it silly
				for (float t = Mathf.Max(first, planeTime - 0.09f); t < planeTime + 0.09f; t += 0.004f)
				{
					Vector3 d = ball.At(t) - transform.position;
					float x = Vector3.Dot(d, offDir) - s.x, y = ball.At(t).y - home.y - s.y, z = Vector3.Dot(d, upPitch) - s.z;
					float cost = Mathf.Abs(x) * 0.25f + Mathf.Max(0f, Mathf.Abs(x) - MaxSlide) + Mathf.Abs(y) * (y < 0f ? 1.5f : 0.8f) + Mathf.Abs(z) * 0.7f + bias;
					if (cost < least) { least = cost; best = clips[k]; at = t; }
				}
			}
			if (best == null) { best = Best(clips[0]); at = Mathf.Max(first, planeTime); }
			return best;
		}

		/// <summary>
		/// Swing so the bat reaches <paramref name="ball"/> after <paramref name="timeToBall"/> seconds of game time.
		/// Returns how far out of reach the ball is, in metres: x to the off side, y up.
		/// </summary>
		public Vector2 PlayShot(string clip, Vector3 ball, float timeToBall)
		{
			if (!info.TryGetValue(clip, out var c)) return Vector2.zero;
			timeToBall = Mathf.Max(0.02f, timeToBall);
			Vector2 gap = Vector2.zero;
			if (c.contactFrame >= 0)
			{
				swingFrom = Mathf.Max(0f, c.contactTime - DownSwing);
				swingLength = c.contactTime - swingFrom;
				swingStart = Time.time; swingEnd = Time.time + timeToBall;
				// The swing speeds up into the ball and is at natural pace exactly at contact.
				swingPower = Mathf.Clamp(timeToBall / swingLength, 0.9f, 1.8f);
				Play(clip, swingFrom, 0f, Mathf.Min(0.10f, timeToBall * 0.5f));

				touch = c.touch;
				sweet = c.sweetSpot * BodyScale;
				swingRoot = transform.position;
				gap = Aim(ball, timeToBall);
				fix = wantFix;
			}
			else { Play(clip, 0f, 1f, 0.12f); swingEnd = -1f; fix = Vector3.zero; }
			// each shot walks back into the stance by itself; the waiting clip takes over when it is there
			returnAt = Time.time + timeToBall + Mathf.Clamp(c.endFrame / (float)Mathf.Max(1, c.fps) - Mathf.Max(0f, c.contactTime) - 0.05f, 0.6f, 3f);
			return gap;
		}

		private Vector3 sweet, swingRoot, wantFix;
		private float touch = 1f; // 0 = the bat stays away from the ball (leave, miss)

		private Vector2 Aim(Vector3 ball, float time)
		{
			if (touch < 0.5f) { slideTarget = swingRoot; wantFix = Vector3.zero; return Vector2.zero; }
			Vector3 want = ball - offDir * sweet.x - upPitch * sweet.z - swingRoot;
			float height = ball.y - (home.y + sweet.y);
			want.y = 0f;
			Vector3 slide = Vector3.ClampMagnitude(want, MaxSlide);
			slideTarget = swingRoot + slide;
			slideSpeed = Mathf.Clamp((slideTarget - transform.position).magnitude / Mathf.Max(0.03f, time), 0.2f, 2.5f);
			// what the feet do not cover, the arms do
			Vector3 rest = want - slide + Vector3.up * height;
			Vector3 full = new Vector3(Vector3.Dot(rest, offDir), rest.y, Vector3.Dot(rest, upPitch)) / BodyScale;
			wantFix = new Vector3(Mathf.Clamp(full.x, -0.22f, 0.22f), Mathf.Clamp(full.y, -0.15f, 0.34f), Mathf.Clamp(full.z, -0.2f, 0.2f)); // arms and a lean; more than that is out of reach
			return new Vector2(full.x - wantFix.x, full.y - wantFix.y) * BodyScale;
		}

		/// <summary>The middle of the blade (for tests).</summary>
		public Vector3 SweetSpot => sweetSpot != null ? sweetSpot.position : transform.position;

		/// <summary>Does the ball hit a leg between these two places?</summary>
		public bool Pads(Vector3 from, Vector3 to)
		{
			for (int i = 0; i <= 4; i++)
			{
				Vector3 p = Vector3.Lerp(from, to, i / 4f);
				for (int l = 0; l < 2; l++)
					if (hip[l] != null && knee[l] != null && foot[l] != null && (Near(p, hip[l].position, knee[l].position) < 0.10f || Near(p, knee[l].position, foot[l].position) < 0.105f)) return true;
			}
			return false;
		}

		private static float Near(Vector3 p, Vector3 a, Vector3 b)
		{
			Vector3 d = b - a; return Vector3.Distance(p, a + d * Mathf.Clamp01(Vector3.Dot(p - a, d) / Mathf.Max(1e-6f, d.sqrMagnitude)));
		}

		private readonly Transform[] hip = new Transform[2], knee = new Transform[2], foot = new Transform[2];
		private float swingFrom, swingLength, swingStart, swingEnd = -1f, swingPower = 1f;
		private Vector3 fix; // hands' correction at contact, in the batter's own space

		public void PlayOnce(string clip) { if (info.ContainsKey(clip)) { Play(clip, 0f, 1f, 0.15f); returnAt = -1f; } }

		private void Play(string clip, float from, float speed, float fade)
		{
			if (anim == null || anim[clip] == null) return;
			var st = anim[clip];
			st.speed = speed;
			if (fade <= 0f || playing == "" || playing == clip) { anim.Stop(); anim.Play(clip); }
			else anim.CrossFade(clip, fade);
			st.time = from;
			playing = clip;
		}

		private void Update()
		{
			transform.position = Vector3.MoveTowards(transform.position, slideTarget, slideSpeed * Time.deltaTime);
			if (followNext) { followNext = false; if (anim != null && anim[playing] != null && anim[playing].speed == 0f) anim[playing].speed = 1f; } // follow-through at natural pace
			if (swingEnd > 0f) fix = Vector3.Lerp(fix, wantFix, 1f - Mathf.Exp(-30f * Time.deltaTime));
			if (swingEnd > 0f && anim != null && anim[playing] != null)
			{
				float u = Mathf.InverseLerp(swingStart, swingEnd, Time.time);
				if (u < 1f) anim[playing].time = swingFrom + swingLength * Mathf.Pow(u, swingPower);
				else
				{
					// one frame shows bat and ball exactly together, whatever the frame rate; the follow-through goes on from there
					contactAt = Time.time; swingEnd = -1f;
					transform.position = slideTarget;
					anim[playing].time = swingFrom + swingLength;
					followNext = true; // the clip would run on by a frame if it got its speed back now
				}
			}
			if (returnAt > 0f && Time.time >= returnAt)
			{
				returnAt = -1f;
				slideTarget = home; slideSpeed = 0.6f; readClip = null; fix = Vector3.zero;
				Play("Idle_Stance", 0f, 1f, 0.25f);
			}
		}

		// ------------------------------------------------------------------ after the clip has posed the body
		private float contactAt = -10f;
		private bool followNext;
		private Transform sweetSpot, spine, head, armR, foreR, handR, armL, foreL, handL;
		private Vector3 headForward;
		private float lookWeight;

		private void FindBones()
		{
			foreach (var t in GetComponentsInChildren<Transform>(true))
				switch (t.name)
				{
					case "Head": head = t; break;
					case "BatSweetSpot": sweetSpot = t; break;
					case "Spine": spine = t; break;
					case "RightArm": armR = t; break;
					case "RightForeArm": foreR = t; break;
					case "RightHand": handR = t; break;
					case "LeftArm": armL = t; break;
					case "LeftForeArm": foreL = t; break;
					case "LeftHand": handL = t; break;
					case "LeftUpLeg": hip[0] = t; break; case "LeftLeg": knee[0] = t; break; case "LeftFoot": foot[0] = t; break;
					case "RightUpLeg": hip[1] = t; break; case "RightLeg": knee[1] = t; break; case "RightFoot": foot[1] = t; break;
				}
			if (head != null) headForward = Quaternion.Inverse(Rot(head)) * Vector3.forward; // the model rests facing +z
		}

		// Left-handers are mirrored by a negative scale, which world rotations cannot express. Everything below
		// therefore works in the batter's own space, where the chain has rotations only.
		private Quaternion Rot(Transform t)
		{
			var q = Quaternion.identity;
			for (; t != null && t != transform; t = t.parent) q = t.localRotation * q;
			return q;
		}

		private Vector3 Pos(Transform t) => transform.InverseTransformPoint(t.position);
		private void Turn(Transform t, Quaternion by) { t.localRotation = Quaternion.Inverse(Rot(t.parent)) * (by * Rot(t)); }

		private static bool CanReach(Transform arm, Transform fore, Transform hand, BatsmanRig rig, Vector3 goal)
		{
			Vector3 a = rig.Pos(arm), e = rig.Pos(fore);
			float upper = Vector3.Distance(a, e), lower = Vector3.Distance(e, rig.Pos(hand)), d = Vector3.Distance(a, goal);
			return d <= (upper + lower) * 0.995f && d >= Mathf.Abs(upper - lower) + 0.02f;
		}

		/// <summary>
		/// Moves both hands by the same amount, so the grip on the bat never opens. What the arms cannot cover the
		/// batter gets by leaning from the waist; what is still missing is left (a ball out of reach).
		/// </summary>
		private void MoveHands(Vector3 move)
		{
			if (armR == null || foreR == null || handR == null || armL == null || foreL == null || handL == null) return;
			Vector3 r0 = Pos(handR), l0 = Pos(handL);
			Quaternion rq = Rot(handR), lq = Rot(handL);
			float share = Share(r0, l0, move);
			if (share < 0.999f && spine != null)
			{
				Vector3 rest = move * (1f - share);
				rest = new Vector3(rest.x, 0f, rest.z + Mathf.Max(0f, -rest.y) * 1.4f); // he bends down to a ball that keeps low
				if (rest.sqrMagnitude > 1e-6f)
				{
					float angle = Mathf.Min(24f, Mathf.Atan2(rest.magnitude, 0.45f) * Mathf.Rad2Deg);
					Turn(spine, Quaternion.AngleAxis(angle, Vector3.Cross(Vector3.up, rest.normalized)));
					share = Share(r0, l0, move);
				}
			}
			Reach(armR, foreR, handR, r0 + move * share, rq);
			Reach(armL, foreL, handL, l0 + move * share, lq);
		}

		private float Share(Vector3 r0, Vector3 l0, Vector3 move)
		{
			bool Ok(float s) => CanReach(armR, foreR, handR, this, r0 + move * s) && CanReach(armL, foreL, handL, this, l0 + move * s);
			if (Ok(1f)) return 1f;
			float lo = 0f, hi = 1f;
			for (int i = 0; i < 8; i++) { float mid = (lo + hi) * 0.5f; if (Ok(mid)) lo = mid; else hi = mid; }
			return lo;
		}

		private void Reach(Transform arm, Transform fore, Transform hand, Vector3 goal, Quaternion keep)
		{
			Vector3 a = Pos(arm), e = Pos(fore), h = Pos(hand);
			float upper = Vector3.Distance(a, e), lower = Vector3.Distance(e, h);
			float d = Mathf.Clamp(Vector3.Distance(a, goal), Mathf.Abs(upper - lower) + 0.02f, (upper + lower) * 0.995f);
			Vector3 axis = Vector3.Cross(e - a, h - e);
			if (axis.sqrMagnitude < 1e-8f) return;
			axis.Normalize();
			float Angle(float x, float y, float z) => Mathf.Acos(Mathf.Clamp((x * x + y * y - z * z) / (2f * x * y), -1f, 1f)) * Mathf.Rad2Deg;
			float bend = 180f - Angle(upper, lower, d);
			Turn(fore, Quaternion.AngleAxis(bend - Vector3.Angle(e - a, h - e), axis));
			Turn(arm, Quaternion.FromToRotation(Pos(hand) - a, goal - a));
			hand.localRotation = Quaternion.Inverse(Rot(hand.parent)) * keep;
		}

		private void LateUpdate()
		{
			if (anim == null) return;
			float w = 0f;
			if (fix.sqrMagnitude > 1e-6f)
			{
				if (swingEnd > 0f) w = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(swingStart, swingEnd, Time.time));
				else w = 1f - Mathf.SmoothStep(0f, 1f, (Time.time - contactAt) / 0.28f);
			}
			if (w > 0.001f) MoveHands(fix * w);

			lookWeight = Mathf.MoveTowards(lookWeight, LookAt != null ? 1f : 0f, Time.deltaTime * 4f);
			if (head != null && LookAt != null && lookWeight > 0f)
			{
				Vector3 to = Pos(LookAt) - Pos(head);
				if (to.sqrMagnitude > 0.04f)
				{
					var full = Quaternion.FromToRotation(Rot(head) * headForward, to.normalized);
					Turn(head, Quaternion.RotateTowards(Quaternion.identity, full, 32f * lookWeight));
				}
			}
		}

		/// <summary>The clip itself, or the closest one this model has.</summary>
		public string Best(string clip)
		{
			if (info.ContainsKey(clip)) return clip;
			switch (clip)
			{
				case "Drive_Lofted": return info.ContainsKey("Loft_Straight") ? "Loft_Straight" : "Drive_Straight";
				case "Punch_Back": return "Drive_Straight";
				case "Drive_Square": return "Drive_Cover";
				case "Loft_Cover": case "Loft_Straight": case "Loft_MidWicket": return info.ContainsKey("Drive_Lofted") ? "Drive_Lofted" : "Loft_Straight";
				case "Hook": return "Pull";
				case "Slog_Sweep": return "Sweep";
				case "Upper_Cut": case "Cut_Late": return "Cut_Square";
				case "Flick": case "Glance_Leg": return "Drive_On";
				default: return "Drive_Straight";
			}
		}

		/// <summary>The stroke asked for first, then the ones a batter would fall back on for the same direction.</summary>
		public IList<string> Strokes(ShotKind k, float offAngle, bool loft, float lengthM, float height)
		{
			options.Clear();
			void Add(string c) { c = Best(c); if (!options.Contains(c)) options.Add(c); }
			Add(ClipFor(k, offAngle, loft, lengthM, height));
			if (k == ShotKind.Defence) { Add("Defence_Front"); Add("Defence_Back"); return options; }
			if (loft)
			{
				if (offAngle > 40f) { Add("Loft_Cover"); Add("Upper_Cut"); Add("Drive_Square"); }
				else if (offAngle < -100f) { }
				else if (offAngle < -28f) { Add("Loft_MidWicket"); Add("Helicopter"); Add("Slog_Sweep"); Add("Pull"); Add("Hook"); }
				else { Add("Loft_Straight"); Add("Helicopter"); Add("Punch_Back"); }
				return options;
			}
			if (offAngle > 100f) { Add("Cut_Late"); Add("Cut_Square"); }
			else if (offAngle > 48f) { Add("Drive_Square"); Add("Cut_Square"); Add("Cut_Late"); }
			else if (offAngle > 14f) { Add("Drive_Cover"); Add("Punch_Back"); }
			else if (offAngle > -14f) { Add("Drive_Straight"); Add("Punch_Back"); }
			else if (offAngle > -42f) { Add("Drive_On"); Add("Flick"); Add("Punch_Back"); }
			else if (offAngle > -118f) { Add("Flick"); Add("Pull"); Add("Hook"); }
			else { Add("Glance_Leg"); Add("Flick"); }
			return options;
		}

		private readonly List<string> options = new List<string>();

		/// <summary><paramref name="height"/>: metres above the pitch at which the ball reaches the bat.</summary>
		public static string ClipFor(ShotKind k, float offAngle, bool loft, float lengthM, float height)
		{
			// Chest high and above: only the clips that meet the ball up there can reach it
			if (height > 1.15f)
				switch (k)
				{
					case ShotKind.Cut: case ShotKind.LateCut: return "Upper_Cut";
					case ShotKind.Pull: case ShotKind.Flick: case ShotKind.Sweep: return height > 1.25f ? "Hook" : "Pull";
					case ShotKind.StraightDrive: case ShotKind.CoverDrive: case ShotKind.OnDrive: case ShotKind.Lofted:
						if (offAngle > 40f) return "Upper_Cut";
						if (offAngle < -28f) return height > 1.25f ? "Hook" : "Pull";
						break;
				}
			// Nobody sweeps or drives a ball at the ribs along the ground
			if (height > 0.95f)
				switch (k)
				{
					case ShotKind.StraightDrive: case ShotKind.CoverDrive: case ShotKind.OnDrive: case ShotKind.Lofted:
						return offAngle > 40f ? (loft ? "Upper_Cut" : "Cut_Square") : offAngle < -28f ? "Pull" : loft ? "Loft_Straight" : "Punch_Back";
					case ShotKind.Flick: case ShotKind.Sweep: return "Pull";
					case ShotKind.Defence: return "Defence_Back";
				}
			switch (k)
			{
				case ShotKind.Defence: return lengthM > 7f ? "Defence_Back" : "Defence_Front";
				case ShotKind.StraightDrive: return "Drive_Straight";
				case ShotKind.Lofted: return lengthM < 2.6f ? "Helicopter" : "Drive_Lofted";
				case ShotKind.CoverDrive: return loft ? "Loft_Cover" : offAngle > 48f ? "Drive_Square" : "Drive_Cover";
				case ShotKind.OnDrive: return loft ? (lengthM < 2.6f ? "Helicopter" : "Loft_MidWicket") : "Drive_On";
				case ShotKind.Cut: return loft ? "Upper_Cut" : "Cut_Square";
				case ShotKind.LateCut: return loft ? "Upper_Cut" : "Cut_Late";
				case ShotKind.Pull: return offAngle < -88f ? "Hook" : "Pull";
				case ShotKind.Flick: return loft ? "Slog_Sweep" : "Flick";
				case ShotKind.Sweep: return loft ? "Slog_Sweep" : "Sweep";
				case ShotKind.Glance: return loft ? "Scoop" : "Glance_Leg";
				default: return "Leave";
			}
		}
	}
}
