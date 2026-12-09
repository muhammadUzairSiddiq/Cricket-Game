using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame
{
	/// <summary>
	/// Real-world cricket ball physics, run in the scene's own scale.
	///
	/// The pitch in this scene is not 20.12 units long, so every quantity is converted through
	/// <see cref="PitchGeometry.Unit"/> (scene units per real metre). Speeds, gravity and drag are the real
	/// values scaled by that factor, which makes the flight time of a 145 km/h ball exactly what it is on a
	/// real pitch (about 0.45 s release to stumps) whatever the size of the stadium model.
	///
	/// In the air
	/// - Quadratic air drag (a seamer loses ~10% of its speed before pitching).
	/// - Gravity; spinners get extra effective gravity from top-spin (the "dip").
	/// - Swing / drift as a late-growing side force: the ball is released on one line and bends late onto
	///   the target, like conventional swing. Swing peaks around 125-138 km/h and is bigger under cloud.
	/// - Spinners drift in the air the opposite way to their turn.
	///
	/// Off the pitch (see <see cref="MatchConditions.Surface"/>)
	/// - Rebound height from the incoming angle and the surface (green tops bounce and seam, dry pitches grip,
	///   turn and bounce unevenly, roads are true).
	/// - Seamers skid on and keep their pace; spinners grip and lose more.
	/// - Seam movement / spin turn as a deviation angle, with random cracks on worn pitches.
	/// After the bounce <see cref="BallFlightAssist"/> keeps gravity and drag at the same real-world scale.
	/// </summary>
	public static class DeliveryPhysics
	{
		public static bool Enabled = true;
		public static bool LogDeliveries = false;

		public enum Style { Pace, Medium, Spin }

		/// <summary>Real air-drag constant of a cricket ball, rho*Cd*A/(2m), per metre.</summary>
		private const float DragPerMetre = 0.0062f;
		private const float DefaultUnit = 8.77f / 20.12f;

		public struct Profile
		{
			public float MinSpeed, MaxSpeed;   // speed meter range in speed units (x10 = km/h on the HUD)
			public float GravityScale;          // in-flight gravity multiplier (top-spin dip)
		}

		public static Profile Get(Style s)
		{
			switch (s)
			{
				case Style.Spin: return new Profile { MinSpeed = 7.4f, MaxSpeed = 9.8f, GravityScale = 1.22f };
				case Style.Medium: return new Profile { MinSpeed = 12.0f, MaxSpeed = 14.0f, GravityScale = 1.0f };
				default: return new Profile { MinSpeed = 13.0f, MaxSpeed = 15.4f, GravityScale = 1.0f };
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

		// Delivery being bowled (read by the bounce)
		private static DeliveryType currentType;
		private static Style currentStyle;
		private static float currentKmh;
		public static string LastBounceNote { get; private set; } = "";

		// ------------------------------------------------------------------ flight
		/// <summary>
		/// Simulates the flight from release to the bounce point. Returns equally time-spaced points
		/// (play them back over <paramref name="flightTime"/>) and the velocity at the moment of pitching.
		/// </summary>
		public static Vector3[] SimulateFlight(Vector3 release, Vector3 bounce, float speedUnits, Style style, DeliveryType type,
			out Vector3 entryVelocity, out float flightTime)
		{
			float U = Unit;
			currentType = type;
			currentStyle = style;
			currentKmh = speedUnits * BowlingSession.KmhPerSpeedUnit;

			Profile p = Get(style);
			float v0 = SceneSpeed(speedUnits) * Random.Range(0.99f, 1.01f);
			float k = DragPerMetre / U;
			float g = 9.81f * U * p.GravityScale;

			Vector3 flat = Flat(bounce - release);
			float D = Mathf.Max(0.05f, flat.magnitude);
			Vector3 dir = flat / D;
			Vector3 side = Vector3.Cross(Vector3.up, dir); // bowler's right

			// Time to cover D with quadratic drag: s(t) = ln(1 + k v0 t) / k
			float T = (Mathf.Exp(k * D) - 1f) / (k * v0);
			flightTime = T;

			// Vertical: lands exactly on the chosen spot
			float vy0 = (bounce.y - release.y + 0.5f * g * T * T) / T;

			// Lateral: late-growing movement m (scene units, + = bowler's right). Released on a line m off
			// the target and bent back onto it: lat(t) = -m t/T + m (t/T)^3
			float m = AirMovementMetres(style, type, currentKmh) * U;

			int n = Mathf.Clamp(Mathf.CeilToInt(T * 120f), 24, 160);
			var pts = new Vector3[n + 1];
			for (int i = 0; i <= n; i++)
			{
				float t = T * i / n;
				float u = t / T;
				float s = Mathf.Log(1f + k * v0 * t) / k;
				float lat = m * (u * u * u - u);
				float y = release.y + vy0 * t - 0.5f * g * t * t;
				Vector3 q = release + dir * s + side * lat;
				q.y = y;
				pts[i] = q;
			}
			pts[n] = bounce;

			float alongV = v0 / (1f + k * v0 * T);
			float latV = 2f * m / T;
			entryVelocity = dir * alongV + side * latV + Vector3.up * (vy0 - g * T);

			if (LogDeliveries)
				Debug.Log($"[PHYSICS] {type} {currentKmh:F0} km/h  T={T:F3}s  air movement={m / U:F2} m  entry={entryVelocity / U} m/s");
			return pts;
		}

		/// <summary>Sideways movement in the air, real metres (+ = toward the bowler's right).</summary>
		private static float AirMovementMetres(Style style, DeliveryType type, float kmh)
		{
			// Right-handed batsman: his off side is on the bowler's left (-), leg side on the bowler's right (+)
			if (style == Style.Spin)
			{
				// Drift: away from the direction of turn, strongest for slow, loopy balls
				float drift = Mathf.Lerp(0.28f, 0.12f, Mathf.InverseLerp(72f, 98f, kmh)) * Random.Range(0.7f, 1.15f)
					* MatchConditions.SwingFactor;
				if (type == DeliveryType.OffSpin) return -drift;   // off-break drifts away, turns in
				if (type == DeliveryType.LegSpin) return drift;    // leg-break drifts in, turns away
				return Random.Range(-0.04f, 0.04f);                // arm ball / straight one
			}

			// Conventional swing: best at 125-138 km/h, less from genuinely quick bowlers
			float swing = kmh < 125f ? Mathf.Lerp(0.42f, 0.62f, Mathf.InverseLerp(105f, 125f, kmh))
				: kmh < 138f ? 0.62f
				: Mathf.Lerp(0.62f, 0.38f, Mathf.InverseLerp(138f, 155f, kmh));
			swing *= MatchConditions.SwingFactor * Random.Range(0.8f, 1.12f);

			switch (type)
			{
				case DeliveryType.Inswing: return swing;       // into the right-hander
				case DeliveryType.Outswing: return -swing;     // away from the right-hander
				case DeliveryType.SeamIn:
				case DeliveryType.SeamOut: return Random.Range(-0.08f, 0.08f); // seam-up, nearly straight in the air
				default: return Random.Range(-0.06f, 0.06f);   // natural wobble
			}
		}

		// ------------------------------------------------------------------ bounce
		/// <summary>Velocity straight off the pitch for a ball arriving with <paramref name="entry"/>.</summary>
		public static Vector3 Bounce(Vector3 entry, Style style)
		{
			var surf = MatchConditions.CurrentSurface();
			bool spin = style == Style.Spin;

			float e = spin ? surf.SpinRestitution : surf.PaceRestitution;
			float keep = spin ? surf.SpinKeep : surf.PaceKeep;
			e *= 1f + Random.Range(-surf.BounceVariation, surf.BounceVariation);
			keep *= 1f + Random.Range(-0.02f, 0.02f);

			// Deviation off the pitch, degrees (+ = toward the bowler's right = into a right-hander)
			float angle;
			switch (currentType)
			{
				case DeliveryType.SeamIn: angle = surf.SeamDegrees * Random.Range(0.55f, 1.05f); break;
				case DeliveryType.SeamOut: angle = -surf.SeamDegrees * Random.Range(0.55f, 1.05f); break;
				case DeliveryType.OffSpin: angle = surf.TurnDegrees * Random.Range(0.75f, 1.15f); break;
				case DeliveryType.LegSpin: angle = -surf.TurnDegrees * Random.Range(0.85f, 1.3f); break; // wrist spin rips more
				default: angle = surf.SeamDegrees * Random.Range(-0.35f, 0.35f); break;
			}
			// Slower spinners get more purchase from the surface
			if (spin) angle *= Mathf.Lerp(1.15f, 0.85f, Mathf.InverseLerp(75f, 98f, currentKmh));

			LastBounceNote = "";
			if (surf.CrackChance > 0f && Random.value < surf.CrackChance)
			{
				// Hit a crack / footmark: either explodes sideways and kicks, or shoots through low
				if (Random.value < 0.55f)
				{
					angle *= spin ? 1.7f : 2.4f;
					e *= 1.18f;
					LastBounceNote = "OFF THE CRACK!";
				}
				else
				{
					e *= 0.55f;
					LastBounceNote = "KEPT LOW";
				}
			}

			Vector3 flat = Flat(entry);
			Vector3 outFlat = Quaternion.AngleAxis(angle, Vector3.up) * flat * keep;
			float up = Mathf.Abs(entry.y) * e;
			Vector3 v = outFlat + Vector3.up * up;
			if (LogDeliveries)
				Debug.Log($"[PHYSICS] bounce {MatchConditions.Pitch}: in={entry / Unit} out={v / Unit} m/s  deviation={angle:F1} deg {LastBounceNote}");
			return v;
		}

		/// <summary>Backward-compatible overload.</summary>
		public static Vector3[] ShapeFlight(Vector3[] path, Style style, float speed, float driftSign, out Vector3 entryVelocity, out float flightTime)
		{
			return SimulateFlight(path[0], path[path.Length - 1], speed, style, currentType, out entryVelocity, out flightTime);
		}

		private static Vector3 Flat(Vector3 v) { v.y = 0f; return v; }
	}

}
