using System;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using CricketGame.Gameplay;

namespace CricketGame.Match
{
	/// <summary>Where the player watches from while he bats.</summary>
	public enum BatView { Stumps, BowlerEnd, Helmet }

	/// <summary>
	/// Portrait camera for everything the bowling cameras do not cover. It works like a television crew: cameras stand
	/// still on their stands and pan and zoom smoothly; a new angle is a cut, never a flight through the air.
	/// While active, the other cameras are switched off.
	/// </summary>
	[DefaultExecutionOrder(1100)]
	public class MatchCamera : MonoBehaviour
	{
		public enum Mode { Off, Menu, Batting, Follow, Result, Shot }
		/// <summary>Cinematic angles between balls and in replays.</summary>
		public enum Angle { Front, CloseUp, LowHero, Walk, Umpire, SideOn, BehindBowler, StumpLow, Aerial, Crowd }

		public Mode Current { get; private set; } = Mode.Off;
		public Camera Cam { get; private set; }
		/// <summary>The camera on screen now.</summary>
		public static Camera Eye { get { if (active != null && active.enabled) return active; return Camera.main; } }
		private static Camera active;

		public BatView View = BatView.Stumps;
		/// <summary>The batter whose eyes the helmet view uses.</summary>
		public Transform BatterHead;
		public Transform BatterRoot;

		private Ground ground;
		private Transform ball, subject, sized;
		private Vector3 sizeWas;
		private Vector3 pos, look, posVel, lookVel, hitDir, stand, bowlerEnd;
		private float fov = 50f, fovVel, startTime, shake, side = 1f;
		private bool cut, held, lofted;
		private Angle angle;
		// after a hit
		private float cutAt, ropeAt, landAt; private Vector3 ropePoint; private int stage;

		public void Init(Ground g, Vector3 bowlerEndAt)
		{
			ground = g; bowlerEnd = bowlerEndAt;
			var go = new GameObject("Match Cam (Portrait)");
			go.transform.SetParent(transform, false);
			Cam = go.AddComponent<Camera>();
			Cam.nearClipPlane = 0.08f;
			Cam.farClipPlane = 1500f;
			Cam.depth = 20f;
			var d = go.AddComponent<UniversalAdditionalCameraData>();
			d.renderPostProcessing = true;
			Cam.enabled = false;
			active = Cam;
		}

		public void Set(Mode m, bool hardCut = true)
		{
			if (m != Current || hardCut) startTime = Time.time;
			Current = m;
			cut |= hardCut;
			CameraViewManager.Suspended = m != Mode.Off;
			if (Cam != null) Cam.enabled = m != Mode.Off;
			ShowHead(true);
			if (grille != null) grille.SetActive(false);
		}

		/// <summary>
		/// The ball has been hit. The present view stays for the moment of contact, then cuts to a camera high behind the batter
		/// (seen from the way the ball goes) that pans with the ball; a six gets a last cut to a camera on the rope.
		/// </summary>
		public void FollowBall(Transform b, Vector3 direction, bool hardCut, PlayOutcome o = null)
		{
			ball = b; hitDir = FlatDir(direction); held = false;
			if (Current == Mode.Off) { cut = true; hardCut = true; }
			ropeAt = o != null && o.Six ? o.FieldTime * 0.84f : float.MaxValue;
			landAt = o != null ? o.FieldTime : 3f;
			ropePoint = o != null ? o.FieldPoint : ground.Striker + hitDir * 60f;
			stage = hardCut ? 1 : 0;
			cutAt = 0.30f;
			// a little off the line of the ball, so that it crosses the picture and does not hide behind the batter
			lofted = o != null && (o.Six || o.Caught || direction.normalized.y > 0.3f);
			stand = ground.Striker - Quaternion.AngleAxis(lofted ? 10f : 14f, Vector3.up) * hitDir * (lofted ? 30f : 17f) + Vector3.up * (lofted ? 12f : 7.5f);
			Set(Mode.Follow, hardCut);
			startTime = Time.time;
		}

		/// <summary>Keep the present frame.</summary>
		public void Hold() { if (Current == Mode.Follow) held = true; }

		/// <summary>A cinematic angle on somebody, until the next Set, Shoot or FollowBall.</summary>
		public void Shoot(Angle a, Transform who, Transform ballToo = null)
		{
			angle = a; subject = who; stand = Vector3.zero; ball = ballToo; side = UnityEngine.Random.value < 0.5f ? -1f : 1f;
			Set(Mode.Shot, true);
		}

		/// <summary>Barrier tasks: show more of the field so the obstacles are on screen.</summary>
		public bool Wide;

		public void Shake(float amount) { shake = Mathf.Max(shake, amount); }

		private static Vector3 FlatDir(Vector3 v) { v.y = 0f; return v.sqrMagnitude > 1e-4f ? v.normalized : Vector3.forward; }

		private void OnDestroy() { CameraViewManager.Suspended = false; if (active == Cam) active = null; }

		/// <summary>Lens angle that shows this many metres from top to bottom at a distance.</summary>
		private static float Lens(float metres, float distance) => Mathf.Clamp(2f * Mathf.Atan(metres * 0.5f / Mathf.Max(1f, distance)) * Mathf.Rad2Deg, 4f, 70f);

		private static Transform Bone(Transform t, string name)
		{
			if (t == null) return null;
			if (t.name == name) return t;
			foreach (Transform c in t) { var r = Bone(c, name); if (r != null) return r; }
			return null;
		}
		private Transform subjectHead, headOf;
		private Vector3 HeadOf(Transform who)
		{
			if (who != headOf) { headOf = who; subjectHead = Bone(who, "Head"); }
			return subjectHead != null ? subjectHead.position : who != null ? who.position + Vector3.up * 1.5f : ground.Striker + Vector3.up * 1.5f;
		}

		private void LateUpdate()
		{
			if (Current == Mode.Off || Cam == null || ground == null) return;
			DisableOthers();
			float dt = Time.deltaTime;
			float t = Time.time - startTime;
			Vector3 p, l, up = Vector3.up, F = ground.Forward, S = ground.Striker; float f, ps = 0.35f, ls = 0.2f, fs = 0.35f;
			switch (Current)
			{
				case Mode.Menu:
				{
					float a = Time.unscaledTime * 3.2f * Mathf.Deg2Rad + 0.6f;
					p = ground.Centre + new Vector3(Mathf.Cos(a) * 46f, 17f, Mathf.Sin(a) * 50f);
					l = ground.Centre + up * 6f;
					f = 58f; ps = 0f;
					break;
				}
				case Mode.Batting: BattingPose(out p, out l, out f, ref ps, ref ls); break;
				case Mode.Follow:
				{
					if (held) { p = pos; l = look; f = fov; break; }
					Vector3 b = ball != null ? ball.position : look;
					if (stage == 0 && t < cutAt)
					{
						// contact: the batting camera only turns its head
						BattingPose(out p, out l, out f, ref ps, ref ls);
						l = Vector3.Lerp(l, b, 0.35f * Mathf.Clamp01(t / cutAt)); ls = 0.22f;
						break;
					}
					if (stage == 0) { stage = 1; cut = true; ShowHead(true); if (grille != null) grille.SetActive(false); }
					if (stage == 1 && t > ropeAt)
					{
						stage = 2; cut = true;
						Vector3 outward = FlatDir(ropePoint - ground.Centre), along = Vector3.Cross(up, outward);
						stand = ropePoint - outward * 9f + along * (Vector3.Dot(along, S - ropePoint) > 0f ? -11f : 11f); stand.y = ground.Y + 1.9f;
					}
					p = stand; ps = 0f; ls = stage == 2 ? 0.16f : 0.13f;
					float far = Vector3.Distance(p, b), high = Mathf.Max(0f, b.y - ground.Y);
					// a tall picture: the ball a little above the middle, the ground and the men under it in view
					l = b; l.y = stage == 2 ? b.y - far * 0.12f : Mathf.Max(ground.Y + 0.8f, b.y - 1f - Mathf.Min(high * 0.4f, 9f));
					f = stage == 2 ? Mathf.Clamp(Lens(20f, far), 30f, 56f) : Mathf.Clamp(Lens(13f + high * 1.15f + 7f * Mathf.Clamp01(1f - t / 1.2f), far), 10f, 48f);
					// the ground stays in the picture: a high ball climbs towards the upper edge instead of dragging the camera into the sky
					Vector3 toBall = b - p; float flat = Mathf.Max(1f, FieldSim.Flat(toBall)), up1 = Mathf.Atan2(toBall.y, flat) * Mathf.Rad2Deg;
					f = Mathf.Max(f, Mathf.Min(64f, up1 * 1.08f + 5f));
					float most = Mathf.Max(up1 - f * 0.45f, f * 0.5f - 4f), now1 = Mathf.Atan2(l.y - p.y, flat) * Mathf.Rad2Deg;
					if (now1 > most) l.y = p.y + Mathf.Tan(most * Mathf.Deg2Rad) * flat;
					fs = 0.3f;
					break;
				}
				case Mode.Shot: ShotPose(t, out p, out l, out f, ref ps, ref ls); break;
				default:
				{
					if (Wide)
					{
						// a high look down the ground, drifting sideways: the player sees every obstacle before the first ball
						float s = Mathf.Sin(t * 0.7f) * 7f;
						p = S + F * 20f + up * 13f + Vector3.Cross(up, F) * s;
						l = S - F * 26f + up * 3f;
						f = 66f;
						break;
					}
					float a = t * 5f - 40f;
					Vector3 d = Quaternion.AngleAxis(a, up) * -F;
					p = S + d * 7f + up * 1.7f;
					l = S - F * 1f + up * 1.2f;
					f = 44f;
					break;
				}
			}
			if (cut) { pos = p; look = l; fov = f; posVel = lookVel = Vector3.zero; fovVel = 0f; cut = false; }
			else if (dt > 0f)
			{
				if (ps <= 0f) { pos = p; posVel = Vector3.zero; } else pos = Vector3.SmoothDamp(pos, p, ref posVel, ps, Mathf.Infinity, dt);
				look = Vector3.SmoothDamp(look, l, ref lookVel, ls, Mathf.Infinity, dt);
				fov = Mathf.SmoothDamp(fov, f, ref fovVel, fs, Mathf.Infinity, dt);
			}
			Quaternion turn = Quaternion.LookRotation(look - pos, up);
			if (shake > 0.001f)
			{
				// a knock on the stand: a quick swing that dies away, not noise
				float s = shake * shake * 0.35f, w = Time.time * 34f;
				turn *= Quaternion.Euler(Mathf.Sin(w) * s, Mathf.Sin(w * 0.77f + 1f) * s * 0.7f, 0f);
				shake = Mathf.MoveTowards(shake, 0f, Time.unscaledDeltaTime * 1.8f);
			}
			Cam.transform.SetPositionAndRotation(pos, turn);
			Cam.fieldOfView = fov;
			if (Current == Mode.Follow && ball != null)
			{
				// a phone picture is small: the ball never shrinks to less than a dot one can follow
				if (ball != sized) { sized = ball; sizeWas = ball.localScale; }
				float seen = Vector3.Distance(pos, ball.position) * Mathf.Tan(fov * 0.5f * Mathf.Deg2Rad) * 2f * 0.0058f;
				ball.localScale = sizeWas * Mathf.Clamp(seen / (0.0905f), 1f, 5f);
			}
		}

		private void BattingPose(out Vector3 p, out Vector3 l, out float f, ref float ps, ref float ls)
		{
			Vector3 F = ground.Forward, S = ground.Striker, up = Vector3.up;
			if (Wide)
			{
				p = S + F * 4.8f + up * 2.7f; l = S - F * 13f + up * 1.85f; f = 58f;
				return;
			}
			switch (View)
			{
				case BatView.BowlerEnd:
					// high behind the bowler's arm on a long lens: the television picture
					p = bowlerEnd - F * 25f + up * 6.4f; l = S - F * 4.9f + up * 0.35f; f = 10.8f;
					return;
				case BatView.Helmet:
					if (BatterHead != null)
					{
						Vector3 e = BatterHead.position; Vector3 to = FlatDir(bowlerEnd - e);
						p = e + up * 0.06f + to * 0.17f; l = bowlerEnd - F * 3f + up * 0.35f; f = 40f; ps = 0.10f; ls = 0.12f;
						ShowHead(false); Grille();
						return;
					}
					break;
			}
			// low behind the stumps on a longer lens: batter and stumps large, the bowler beyond them not too small
			p = S + F * 5.5f + up * 1.9f; l = S - F * 9f + up * 0.72f; f = 30f;
		}

		private void ShotPose(float t, out Vector3 p, out Vector3 l, out float f, ref float ps, ref float ls)
		{
			Vector3 F = ground.Forward, R = ground.Right, S = ground.Striker, up = Vector3.up;
			Vector3 head = HeadOf(subject), at = subject != null ? subject.position : S, face = subject != null ? FlatDir(subject.forward) : -F;
			Vector3 cross = Vector3.Cross(up, face);
			float push = Mathf.SmoothStep(0f, 1f, t / 5f);
			ps = 0f; ls = 0.25f;
			switch (angle)
			{
				case Angle.Front: // from the bowler's end at chest height: batter, stumps, keeper and slip behind him
					p = S - F * 9.5f + R * (side * 1.3f) + up * 1.45f; l = S + up * 0.95f + R * (Vector3.Dot(head - S, R) * 0.55f); f = Mathf.Lerp(17.5f, 16.2f, push);
					break;
				case Angle.CloseUp:
					p = at + face * 5.2f + cross * (side * 1.7f); p.y = head.y + 0.02f; l = head - up * 0.20f; f = Mathf.Lerp(12.5f, 11f, push);
					break;
				case Angle.LowHero:
					p = at + face * 4.4f + cross * (side * 1.5f); p.y = ground.Y + 0.55f; l = Vector3.Lerp(at, head, 0.62f); f = Mathf.Lerp(31f, 28f, push);
					break;
				case Angle.Walk: // full figure from the front, the camera stands and pans
					if (stand == Vector3.zero) { stand = at + face * 9f + cross * (side * 2.5f); stand.y = ground.Y + 1.5f; }
					p = stand; l = Vector3.Lerp(at, head, 0.55f); f = Lens(2.9f, Vector3.Distance(p, l));
					break;
				case Angle.Umpire:
					p = at + face * 7f + cross * (side * 0.9f); p.y = ground.Y + 1.5f; l = at + up * 1.28f; f = 21f;
					break;
				case Angle.SideOn: // square of the wicket, low, with the ball
				{
					p = S - F * 1.2f - R * (side * 13f) + up * 1.25f;
					Vector3 b = ball != null && ball.gameObject.activeInHierarchy ? ball.position : S; float w = Mathf.Clamp01(1f - (FieldSim.Flat(b - S) - 2f) / 5f);
					l = Vector3.Lerp(S - F * 1.1f + up * 0.95f, b, 0.25f * w); f = 18f;
					break;
				}
				case Angle.BehindBowler:
				{
					p = bowlerEnd - F * 9f + R * (side * 0.8f) + up * 3.1f; l = S + up * 0.75f; f = 9.5f;
					break;
				}
				case Angle.StumpLow:
					p = S + F * 3.6f + R * (side * 1.7f) + up * 0.42f; l = S - F * 0.5f + up * 0.62f; f = 34f;
					break;
				case Angle.Crowd:
				{
					Vector3 d = Quaternion.AngleAxis(side * 62f + t * 2.2f * side, up) * -F;
					p = ground.Centre + d * 38f + up * 3f; l = ground.Centre + d * 82f + up * 8.5f; f = 17f;
					break;
				}
				default: // Aerial: high over the stand, drifting
				{
					Vector3 d = Quaternion.AngleAxis(28f * side + t * 1.6f, up) * F;
					p = ground.Centre + d * 74f + up * 34f; l = ground.Centre - d * 6f; f = 50f;
					break;
				}
			}
		}

		// ------------------------------------------------------------------ the helmet view must not look at the inside of the head
		private Renderer[] headParts; private Transform headPartsOf; private bool headShown = true;
		private void ShowHead(bool on)
		{
			if (on == headShown && (on || BatterRoot == headPartsOf)) return;
			if (!on && BatterRoot != headPartsOf && BatterRoot != null)
			{
				headPartsOf = BatterRoot;
				headParts = Array.FindAll(BatterRoot.GetComponentsInChildren<Renderer>(true), r => r.name.Contains("_Hair") || r.name.Contains("_Beard") || r.name.Contains("Eye") || r.name.Contains("_Lash") || r.name.Contains("_Teeth") || r.name.Contains("_Tongue") || r.name.Contains("_Helmet") || r.name.Contains("_Skin"));
			}
			headShown = on;
			if (headParts != null) foreach (var r in headParts) if (r != null) r.forceRenderingOff = !on;
		}

		private GameObject grille;
		/// <summary>The bars and the peak of his own helmet, close to the eyes.</summary>
		private void Grille()
		{
			if (grille == null)
			{
				grille = new GameObject("Helmet from inside"); grille.transform.SetParent(Cam.transform, false);
				foreach (var (y, w, a) in new[] { (0.079f, 0.022f, 1f), (-0.034f, 0.0017f, 0.92f), (-0.050f, 0.0017f, 0.92f), (-0.066f, 0.0019f, 0.92f) })
				{
					var go = new GameObject("Bar"); go.transform.SetParent(grille.transform, false);
					var line = go.AddComponent<LineRenderer>();
					line.useWorldSpace = false; line.sharedMaterial = RuntimeMaterials.Unlit(new Color(0.03f, 0.035f, 0.04f, a)); line.widthMultiplier = w;
					line.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; line.positionCount = 13; line.alignment = LineAlignment.View;
					for (int i = 0; i < 13; i++) { float x = (i - 6) / 6f; line.SetPosition(i, new Vector3(x * 0.075f, y + (y > 0f ? -0.012f : 0.010f) * x * x, 0.2f - 0.02f * x * x)); }
				}
			}
			if (!grille.activeSelf) grille.SetActive(true);
		}

		private Camera[] others;
		private float nextScan;
		private void DisableOthers()
		{
			if (others == null || Time.unscaledTime > nextScan) { others = FindObjectsByType<Camera>(FindObjectsInactive.Include); nextScan = Time.unscaledTime + 1f; }
			foreach (var c in others)
				if (c != null && c != Cam && c.enabled && c.gameObject.activeInHierarchy && c.name != "PortraitCamera") { c.enabled = false; parked.Add(c); }
		}

		private readonly System.Collections.Generic.HashSet<Camera> parked = new System.Collections.Generic.HashSet<Camera>();

		/// <summary>Hands the screen back to the bowling cameras.</summary>
		public void Release()
		{
			Set(Mode.Off);
			foreach (var c in parked) if (c != null && c.name != "Director Cam (Cinematic)") c.enabled = true;
			parked.Clear();
		}
	}
}
