using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame
{
	/// <summary>
	/// Style-aware ball flight and pitch response.
	///
	/// Before, every delivery followed the same sine-arc path and was handed a fixed "resume" velocity
	/// (at least 10 m/s forward, 4.5 m/s down) when it reached the pitch, so a 90 km/h spinner and a
	/// 145 km/h quick hit the surface identically and bounced the same.
	///
	/// Now:
	/// - Flight is ballistic from the release point, timed by the ball's horizontal speed. A quick's ball
	///   is fired slightly downward and arrives flat and fast; a spinner's ball is tossed up, loops and dips
	///   (stronger effective gravity models the over-spin dip) and lands steeper and slower.
	/// - Spinners drift in the air (curving away from the direction they will turn).
	/// - The pitch response depends on style: pace skids on (keeps ~86% of its speed) and kicks up with
	///   more height; spin grips (loses ~22%), sits lower, then turns.
	/// All numbers are in scene units (metres; the pitch in this scene is 8.77 m long).
	/// </summary>
	public static class DeliveryPhysics
	{
		public static bool Enabled = true;
		public static bool LogDeliveries = false;

		public enum Style { Pace, Medium, Spin }

		public struct Profile
		{
			public float MinSpeed, MaxSpeed;   // scene units per second (x10 = km/h on the HUD)
			public float GravityScale;          // in-flight gravity multiplier (dip)
			public float HorizontalKeep;        // fraction of horizontal speed kept at the bounce
			public float VerticalRestitution;   // fraction of downward speed returned upward
			public float MaxApex;               // cap on post-bounce height above the pitch (m)
			public float Drift;                 // peak sideways drift in the air (m)
			public float Variation;             // random pitch variation (fraction)
		}

		public static Profile Get(Style s)
		{
			switch (s)
			{
				case Style.Spin:
					return new Profile { MinSpeed = 7.2f, MaxSpeed = 9.6f, GravityScale = 1.6f, HorizontalKeep = 0.78f,
						VerticalRestitution = 0.42f, MaxApex = 1.05f, Drift = 0.11f, Variation = 0.06f };
				case Style.Medium:
					return new Profile { MinSpeed = 12.4f, MaxSpeed = 14.6f, GravityScale = 1.0f, HorizontalKeep = 0.84f,
						VerticalRestitution = 0.56f, MaxApex = 1.8f, Drift = 0f, Variation = 0.05f };
				default:
					return new Profile { MinSpeed = 13.2f, MaxSpeed = 15.4f, GravityScale = 1.0f, HorizontalKeep = 0.86f,
						VerticalRestitution = 0.6f, MaxApex = 2.1f, Drift = 0f, Variation = 0.05f };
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

		// ------------------------------------------------------------------ flight
		/// <summary>
		/// Re-times a delivery path as a real ballistic flight. Keeps the path's sideways shape (swing, seam
		/// angle), resamples it at equal horizontal steps (= equal time at constant horizontal speed) and sets
		/// the height of every point from projectile motion. Returns the velocity the ball has as it reaches
		/// the pitch.
		/// </summary>
		public static Vector3[] ShapeFlight(Vector3[] path, Style style, float speed, float driftSign, out Vector3 entryVelocity, out float flightTime)
		{
			Profile p = Get(style);
			int n = 48;
			Vector3 start = path[0], end = path[path.Length - 1];

			// Horizontal arc length of the source path
			float[] cum = new float[path.Length];
			for (int i = 1; i < path.Length; i++)
				cum[i] = cum[i - 1] + Flat(path[i] - path[i - 1]).magnitude;
			float total = Mathf.Max(0.01f, cum[path.Length - 1]);

			float h = Mathf.Max(1f, speed);
			flightTime = total / h;
			float g = Physics.gravity.magnitude * p.GravityScale;
			float T = flightTime;
			float vy0 = (end.y - start.y + 0.5f * g * T * T) / T;

			Vector3 dir = Flat(end - start).normalized;
			Vector3 side = Vector3.Cross(Vector3.up, dir);
			float drift = p.Drift * driftSign;

			var outPath = new Vector3[n + 1];
			int seg = 0;
			for (int k = 0; k <= n; k++)
			{
				float s = (float)k / n;
				float d = s * total;
				while (seg < path.Length - 2 && cum[seg + 1] < d) seg++;
				float segLen = Mathf.Max(1e-5f, cum[seg + 1] - cum[seg]);
				Vector3 q = Vector3.Lerp(path[seg], path[seg + 1], Mathf.Clamp01((d - cum[seg]) / segLen));
				float t = s * T;
				q.y = start.y + vy0 * t - 0.5f * g * t * t;
				// Drift: curves away from the straight line and back onto the target (peaks ~60% of the way)
				if (drift != 0f) q += side * (drift * 6.75f * s * s * (1f - s));
				outPath[k] = q;
			}
			outPath[n] = new Vector3(end.x, end.y, end.z);

			Vector3 lastFlat = Flat(outPath[n] - outPath[n - 1]).normalized;
			if (lastFlat.sqrMagnitude < 0.5f) lastFlat = dir;
			entryVelocity = lastFlat * h + Vector3.up * (vy0 - g * T);
			return outPath;
		}

		// ------------------------------------------------------------------ bounce
		/// <summary>Velocity straight off the pitch for a ball arriving with <paramref name="entry"/>.</summary>
		public static Vector3 Bounce(Vector3 entry, Style style)
		{
			Profile p = Get(style);
			float vary = 1f + Random.Range(-p.Variation, p.Variation);
			Vector3 flat = Flat(entry) * p.HorizontalKeep * Mathf.Lerp(1f, vary, 0.5f);
			float up = Mathf.Abs(entry.y) * p.VerticalRestitution * vary;

			// Keep the rebound inside a believable band for the style
			float g = Physics.gravity.magnitude;
			float maxUp = Mathf.Sqrt(2f * g * p.MaxApex);
			up = Mathf.Clamp(up, 1.0f, maxUp);
			return flat + Vector3.up * up;
		}

		private static Vector3 Flat(Vector3 v) { v.y = 0f; return v; }
	}
}
