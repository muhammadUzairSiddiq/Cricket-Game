using System.Collections.Generic;
using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame
{
	/// <summary>
	/// Real cricket ball physics, run in the scene's own scale (<see cref="PitchGeometry.Unit"/>, scene units per real metre).
	///
	/// In the air: gravity, air drag, the lift or dip and drift of a spinning ball (Magnus force), and the side force
	/// of the seam, which grows on the way down so the ball bends late. Swing is best round 125-138 km/h and under cloud.
	///
	/// Off the pitch: the ball grips the surface with friction. How much it turns, slows, skids or kicks follows from
	/// its spin, how steeply it lands and the pitch (see <see cref="MatchConditions.Surface"/>). A seamer's ball also
	/// jags a degree or two when it lands on the seam. The ball that comes out of it is played by <see cref="BallFlight"/>.
	/// </summary>
	public static class DeliveryPhysics
	{
		public static bool Enabled = true;
		public static bool LogDeliveries = false;
		/// <summary>Swing, seam and turn multiplier of the current bowler (player card and meter quality).</summary>
		public static float MovementFactor = 1f;

		public enum Style { Pace, Medium, Spin }

		/// <summary>Real air-drag constant of a cricket ball, rho*Cd*A/(2m), per metre.</summary>
		private const float DragPerMetre = 0.0062f;
		private const float DefaultUnit = 8.77f / 20.12f;

		public struct Profile
		{
			public float MinSpeed, MaxSpeed;   // speed meter range in speed units (x10 = km/h on the HUD)
		}

		public static Profile Get(Style s)
		{
			switch (s)
			{
				case Style.Spin: return new Profile { MinSpeed = 7.4f, MaxSpeed = 9.8f };
				case Style.Medium: return new Profile { MinSpeed = 12.0f, MaxSpeed = 14.0f };
				default: return new Profile { MinSpeed = 13.0f, MaxSpeed = 15.4f };
			}
		}

		/// <summary>Style of the active bowler (falls back to the delivery type).</summary>
		public static Style CurrentStyle(DeliveryType delivery)
		{
			var session = BowlingSession.Instance;
			if (session != null && session.CurrentBowler != null)
			{
				BowlerInfo info = session.CurrentInfo;
				if (info.Category == BowlerCategory.Spin) return Style.Spin;
				if (!string.IsNullOrEmpty(info.Style) && info.Style.Contains("Medium")) return Style.Medium;
				return Style.Pace;
			}
			return delivery == DeliveryType.LegSpin || delivery == DeliveryType.OffSpin ? Style.Spin : Style.Pace;
		}

		/// <summary>Scene units per real metre.</summary>
		public static float Unit
		{
			get
			{
				var s = BowlingSession.Instance;
				return s != null && s.Pitch != null && s.Pitch.IsValid ? s.Pitch.Unit : DefaultUnit;
			}
		}

		/// <summary>Real speed of a meter value (speed units) in scene units per second.</summary>
		public static float SceneSpeed(float speedUnits) => speedUnits * BowlingSession.KmhPerSpeedUnit / 3.6f * Unit;

		public static string LastBounceNote { get; private set; } = "";
		private const float Radius = 0.036f;                 // metres
		private const float AirPerMass = 0.0153f;            // rho * A / (2 m), per metre

		public struct Plan { public float BounceTime, Kick; public Vector3 Spin; }

		/// <summary>
		/// The whole delivery in steps of <see cref="BallFlight.Dt"/>, from the hand through the chosen spot to well behind the stumps.
		/// </summary>
		public static Plan Trajectory(Vector3 release, Vector3 bounce, float speedUnits, Style style, DeliveryType type, List<Vector3> pos, List<Vector3> vel)
		{
			float U = Unit, kmh = speedUnits * BowlingSession.KmhPerSpeedUnit, v0 = kmh / 3.6f * Random.Range(0.99f, 1.01f);
			Vector3 fwd = Flat(bounce - release); float D = Mathf.Max(0.05f, fwd.magnitude) / U; fwd.Normalize();
			Vector3 right = Vector3.Cross(Vector3.up, fwd);  // the bowler's right = into a right-handed batter
			float ground = bounce.y + Radius * U, drop = (ground - release.y) / U;

			Vector3 spin = SpinOf(style, type, kmh, fwd, right);
			float T = (Mathf.Exp(DragPerMetre * D) - 1f) / (DragPerMetre * v0);
			// a steady push that moves the ball m metres sideways by the time it pitches
			float side = 2f * SwingMetres(style, type, kmh) * MovementFactor / (T * T);

			// Aim: like a bowler, correct the direction until the ball lands on the spot
			float up = (drop + 4.905f * T * T) / T, across = -side * T * 0.5f, tb = T;
			Vector3 p = Vector3.zero, v = Vector3.zero;
			for (int i = 0; i < 7; i++)
			{
				p = Vector3.zero; tb = 0f; float flat = Mathf.Sqrt(Mathf.Max(1f, v0 * v0 - up * up - across * across));
				v = fwd * flat + right * across + Vector3.up * up;
				while (Vector3.Dot(p, fwd) < D && tb < 3f) { Step(ref p, ref v, spin, right * side * (0.4f + 1.2f * tb / T), BallFlight.Dt); tb += BallFlight.Dt; }
				float over = (Vector3.Dot(p, fwd) - D) / Mathf.Max(1f, Vector3.Dot(v, fwd));
				up -= (p.y - v.y * over - drop) / tb; across -= (Vector3.Dot(p, right) - Vector3.Dot(v, right) * over) / tb;
			}

			pos.Clear(); vel.Clear();
			p = Vector3.zero; tb = 0f;
			v = fwd * Mathf.Sqrt(Mathf.Max(1f, v0 * v0 - up * up - across * across)) + right * across + Vector3.up * up;
			var plan = new Plan { Kick = 1f, Spin = spin, BounceTime = -1f };
			LastBounceNote = "";
			for (int i = 0; i < 620; i++)
			{
				pos.Add(release + p * U); vel.Add(v * U);
				Vector3 was = p, vWas = v;
				Step(ref p, ref v, spin, plan.BounceTime < 0f ? right * side * (0.4f + 1.2f * tb / T) : Vector3.zero, BallFlight.Dt);
				tb += BallFlight.Dt;
				if (p.y > drop || v.y >= 0f) continue;
				float part = Mathf.Clamp01((was.y - drop) / Mathf.Max(1e-5f, was.y - p.y));
				p = Vector3.Lerp(was, p, part); p.y = drop; Vector3 entry = Vector3.Lerp(vWas, v, part);
				v = Pitched(entry, ref spin, style, type, fwd, right, plan.BounceTime < 0f, ref plan.Kick);
				if (plan.BounceTime < 0f)
				{
					plan.BounceTime = (i + part) * BallFlight.Dt;
					if (LogDeliveries) Debug.Log($"[PHYSICS] {type} {kmh:F0} km/h {MatchConditions.Pitch} T {plan.BounceTime:F3} s in {Local(entry, fwd, right)} out {Local(v, fwd, right)} turn {Vector3.SignedAngle(Flat(entry), Flat(v), Vector3.up):F1} deg {LastBounceNote}");
				}
				Step(ref p, ref v, spin, Vector3.zero, BallFlight.Dt * (1f - part));
			}
			return plan;
		}

		/// <summary>Goes on from a deflection: gravity, drag and bounces until it lies still.</summary>
		public static void Carry(Vector3 at, Vector3 velocity, List<Vector3> pos, List<Vector3> vel, float seconds)
		{
			float U = Unit, ground = Ground() + Radius * U; Vector3 p = Vector3.zero, v = velocity / U;
			for (float t = 0f; t < seconds; t += BallFlight.Dt)
			{
				pos.Add(at + p * U); vel.Add(v * U);
				Step(ref p, ref v, Vector3.zero, Vector3.zero, BallFlight.Dt);
				if (at.y + p.y * U > ground || v.y >= 0f) continue;
				p.y = (ground - at.y) / U;
				v = v.y > -0.8f ? new Vector3(v.x * 0.995f, 0f, v.z * 0.995f) : new Vector3(v.x * 0.75f, -v.y * 0.42f, v.z * 0.75f);
			}
		}

		private static float Ground() { var s = BowlingSession.Instance; return s != null && s.Pitch != null ? s.Pitch.GroundY : 0f; }
		private static string Local(Vector3 v, Vector3 f, Vector3 r) => $"({Vector3.Dot(v, f):F1} along, {v.y:F1} up, {Vector3.Dot(v, r):F1} right)";

		private static void Step(ref Vector3 p, ref Vector3 v, Vector3 spin, Vector3 push, float dt)
		{
			float s = v.magnitude; Vector3 a = Vector3.down * 9.81f - v * (DragPerMetre * s) + push;
			float turn = spin.magnitude;
			if (turn > 1f && s > 1f)
			{
				Vector3 c = Vector3.Cross(spin / turn, v / s);       // which way the air is thrown
				float lift = Mathf.Min(0.33f, Radius * turn / s);      // lift coefficient grows with surface speed over ball speed
				a += c * (AirPerMass * lift * s * s * 0.8f);
			}
			v += a * dt; p += v * dt;
		}

		/// <summary>Revolutions the fingers put on the ball, radians a second. Unity's left-handed axes: spin x radius = surface speed.</summary>
		private static Vector3 SpinOf(Style style, DeliveryType type, float kmh, Vector3 fwd, Vector3 right)
		{
			if (style != Style.Spin) return -right * 150f;             // upright seam, backspin off the fingers
			float rev = Mathf.Lerp(215f, 180f, Mathf.InverseLerp(72f, 98f, kmh)) * Random.Range(0.88f, 1.1f) * Mathf.Lerp(0.6f, 1f, MovementFactor);
			switch (type)
			{
				case DeliveryType.OffSpin: return (-fwd * 0.76f - Vector3.up * 0.34f + right * 0.55f).normalized * rev;             // drifts away, turns in
				case DeliveryType.LegSpin: return (fwd * 0.80f + Vector3.up * 0.38f + right * 0.45f).normalized * (rev * 1.12f);    // drifts in, turns away
				default: return -right * (rev * 0.7f);                 // slider: backspin, skids on low
			}
		}

		/// <summary>Sideways movement in the air by the time it pitches, real metres (+ = the bowler's right).</summary>
		private static float SwingMetres(Style style, DeliveryType type, float kmh)
		{
			if (style == Style.Spin) return 0f;                        // the drift comes from the spin
			float swing = kmh < 125f ? Mathf.Lerp(0.40f, 0.58f, Mathf.InverseLerp(105f, 125f, kmh))
				: kmh < 138f ? 0.58f : Mathf.Lerp(0.58f, 0.36f, Mathf.InverseLerp(138f, 155f, kmh));
			swing *= MatchConditions.SwingFactor * Random.Range(0.75f, 1.12f);
			switch (type)
			{
				case DeliveryType.Inswing: return swing;
				case DeliveryType.Outswing: return -swing;
				default: return Random.Range(-0.08f, 0.08f);           // seam-up: nearly straight
			}
		}

		/// <summary>The bounce: rebound, then friction against the slipping surface of the ball until it grips.</summary>
		private static Vector3 Pitched(Vector3 v, ref Vector3 spin, Style style, DeliveryType type, Vector3 fwd, Vector3 right, bool first, ref float kick)
		{
			var surf = MatchConditions.CurrentSurface();
			float down = -v.y, e = (style == Style.Spin ? surf.SpinRestitution : surf.PaceRestitution) * Mathf.Lerp(1.06f, 0.86f, Mathf.InverseLerp(4f, 11f, down));
			float jag = 0f;
			if (first)
			{
				kick = 1f + Mathf.Clamp(Normal() * 0.5f, -1f, 1f) * surf.BounceVariation;
				if (style != Style.Spin)
				{
					float luck = Mathf.Abs(Normal()) * 0.45f + 0.35f;   // how squarely it lands on the seam
					jag = type == DeliveryType.SeamIn ? luck : type == DeliveryType.SeamOut ? -luck : Normal() * 0.22f;
					jag *= surf.SeamDegrees * MovementFactor;
				}
				if (surf.CrackChance > 0f && Random.value < surf.CrackChance)
				{
					if (Random.value < 0.55f) { kick *= 1.18f; jag += Mathf.Sign(Random.value - 0.5f) * Random.Range(1f, 2.6f); LastBounceNote = "OFF THE CRACK!"; }
					else { kick *= 0.55f; LastBounceNote = "KEPT LOW"; }
				}
				e *= kick;
			}
			else e *= 0.9f;
			Vector3 arm = Vector3.down * Radius, slip = Flat(v) + Flat(Vector3.Cross(spin, arm));
			float most = surf.Grip * (1f + e) * down, need = slip.magnitude * 2f / 7f * 1.1f;
			Vector3 push = slip.sqrMagnitude > 1e-6f ? -slip.normalized * Mathf.Min(most, need) : Vector3.zero;
			spin += Vector3.Cross(arm, push) / (0.4f * Radius * Radius);
			Vector3 o = Quaternion.AngleAxis(jag, Vector3.up) * (Flat(v) + push);
			return o + Vector3.up * (down * e);
		}

		private static float Normal() => Mathf.Sqrt(-2f * Mathf.Log(1f - Random.value * 0.9999f)) * Mathf.Cos(6.2831853f * Random.value);
		private static Vector3 Flat(Vector3 v) { v.y = 0f; return v; }
	}
}
