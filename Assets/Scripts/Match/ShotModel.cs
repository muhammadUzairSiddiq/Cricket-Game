using UnityEngine;
using CricketGame.Gameplay;
using CricketGame.Meta;

namespace CricketGame.Match
{
	public enum Grade { Perfect, Good, Ok, Early, Late, Miss, Leave }

	public enum ShotKind { Defence, StraightDrive, CoverDrive, OnDrive, Cut, LateCut, Pull, Flick, Glance, Sweep, Lofted, Leave }

	/// <summary>What the batter did with one ball. Angles are degrees from "straight back past the bowler", + = off side.</summary>
	public struct ShotInput
	{
		public bool Swung;
		public bool Block;
		public float OffAngle;
		public float Loft;       // 0 along the ground .. 1 full loft
		public float ErrorMs;    // + = late, - = early (real milliseconds)
	}

	/// <summary>The ball as it reaches the bat.</summary>
	public struct BallAtBat
	{
		public float LengthM;    // pitched this many metres in front of the stumps
		public float LineOff;    // metres from middle stump, + = off side
		public float Height;
		public float Kmh;
		public bool Spin;
		public bool HardToHit;   // yorker specialist's yorker
		public Vector3 Velocity; // m/s as it reaches the bat: x to the off side, y up, z towards the bowler. Zero = work it out from Kmh
		public float MissSide;   // metres the ball is further to the off side than the batter played for (it swung, seamed or turned)
		public string Stroke;    // the clip he plays, if there is a body to play it
		public float MissHigh;   // metres it is higher than he played for
	}

	public struct ShotResult
	{
		public Grade Grade;
		public ShotKind Kind;
		public bool Contact, Edge;
		public bool ChopOn;      // inside edge back onto the stumps
		public float OffAngle, Speed, Elevation;
	}

	/// <summary>Turns timing and direction into ball speed and angle. Used for the player and the AI alike.</summary>
	public static class ShotModel
	{
		public const float PerfectMs = 45f, GoodMs = 95f, OkMs = 150f, EdgeMs = 215f;

		public static Grade GradeOf(float errorMs, float window)
		{
			float e = Mathf.Abs(errorMs) / Mathf.Max(0.1f, window);
			if (e <= PerfectMs) return Grade.Perfect;
			if (e <= GoodMs) return Grade.Good;
			if (e <= OkMs) return Grade.Ok;
			if (e <= EdgeMs) return errorMs > 0f ? Grade.Late : Grade.Early;
			return Grade.Miss;
		}

		/// <summary>Timing window multiplier for a batter: better timing stat = a little more room.</summary>
		public static float Window(PlayerCard c, int cardLevel)
		{
			float w = Mathf.Lerp(0.88f, 1.18f, PlayerCatalog.Stat(c.Timing, cardLevel) / 100f);
			return c.Bat == BatterPower.Anchor ? w * 1.12f : w;
		}

		public static float PowerOf(PlayerCard c, int cardLevel, bool spin, int ballsFaced, int ballsLeft)
		{
			float p = Mathf.Lerp(0.86f, 1.10f, PlayerCatalog.Stat(c.Power, cardLevel) / 100f);
			if (c.Bat == BatterPower.Anchor) p *= 0.96f;
			if (c.Bat == BatterPower.SpinHitter && spin) p *= 1.12f;
			if (c.Bat == BatterPower.PaceHitter && !spin) p *= 1.10f;
			if (c.Bat == BatterPower.Finisher && ballsLeft <= 6) p *= 1.15f;
			if (c.Bat == BatterPower.Opener && ballsFaced < 6) p *= 1.12f;
			return p;
		}

		public static ShotKind KindFor(float offAngle, float lengthM, bool loft, bool spin)
		{
			float a = Mathf.Abs(offAngle);
			bool off = offAngle >= 0f;
			if (a < 14f) return loft ? ShotKind.Lofted : ShotKind.StraightDrive;
			if (off)
			{
				if (a < 62f) return ShotKind.CoverDrive;
				return a < 118f ? ShotKind.Cut : ShotKind.LateCut;
			}
			if (a < 42f) return ShotKind.OnDrive;
			if (a < 118f)
			{
				if (lengthM > 7f) return ShotKind.Pull;
				return spin ? ShotKind.Sweep : ShotKind.Flick;
			}
			return ShotKind.Glance;
		}

		public static string Name(ShotKind k, bool loft)
		{
			switch (k)
			{
				case ShotKind.StraightDrive: return "STRAIGHT DRIVE";
				case ShotKind.CoverDrive: return loft ? "LOFTED COVER DRIVE" : "COVER DRIVE";
				case ShotKind.OnDrive: return loft ? "OVER LONG-ON" : "ON DRIVE";
				case ShotKind.Cut: return loft ? "UPPER CUT" : "SQUARE CUT";
				case ShotKind.LateCut: return "LATE CUT";
				case ShotKind.Pull: return "PULL SHOT";
				case ShotKind.Flick: return "FLICK";
				case ShotKind.Glance: return "LEG GLANCE";
				case ShotKind.Sweep: return loft ? "SLOG SWEEP" : "SWEEP";
				case ShotKind.Lofted: return "LOFTED DRIVE";
				case ShotKind.Leave: return "LEFT ALONE";
				default: return "DEFENDED";
			}
		}

		/// <summary>What the commentator calls the stroke that was really played.</summary>
		public static string NameOf(string clip, ShotKind k, bool loft)
		{
			switch (clip)
			{
				case "Drive_Straight": return "STRAIGHT DRIVE";
				case "Drive_Cover": return "COVER DRIVE";
				case "Drive_Square": return "SQUARE DRIVE";
				case "Drive_On": return "ON DRIVE";
				case "Punch_Back": return "BACK FOOT PUNCH";
				case "Loft_Straight": case "Drive_Lofted": return "LOFTED DRIVE";
				case "Loft_Cover": return "LOFTED COVER DRIVE";
				case "Loft_MidWicket": return "OVER LONG-ON";
				case "Helicopter": return "HELICOPTER SHOT";
				case "Flick": return "FLICK";
				case "Glance_Leg": return "LEG GLANCE";
				case "Sweep": return "SWEEP";
				case "Slog_Sweep": return "SLOG SWEEP";
				case "Scoop": return "SCOOP";
				case "Cut_Square": return "SQUARE CUT";
				case "Cut_Late": return "LATE CUT";
				case "Upper_Cut": return "UPPER CUT";
				case "Pull": return "PULL SHOT";
				case "Hook": return "HOOK SHOT";
				default: return Name(k, loft);
			}
		}

		/// <summary>How well a direction suits a length: a pull off a bouncer is good, off a yorker it is not.</summary>
		public static float Suitability(float offAngle, BallAtBat b)
		{
			float a = Mathf.Abs(offAngle);
			bool off = offAngle >= 0f;
			float s;
			if (a < 62f && (off || a < 42f)) s = b.LengthM < 7f ? 1.04f : Mathf.Lerp(1.0f, 0.82f, Mathf.InverseLerp(7f, 11f, b.LengthM));
			else if (a < 118f)
			{
				s = Mathf.Lerp(0.78f, 1.06f, Mathf.InverseLerp(3f, 8.5f, b.LengthM));
				if (!off && b.Spin) s = Mathf.Max(s, 0.98f);
				// square on the off side needs width; working to leg needs the ball straight
				if (off && b.LineOff < 0.05f) s *= 0.86f;
				if (!off && b.LineOff > 0.45f) s *= 0.88f;
			}
			else s = 0.62f;
			if (b.LengthM < 2.2f) s *= b.HardToHit ? 0.72f : 0.86f; // yorker
			return s;
		}

		private const float HalfBlade = 0.054f, BallRadius = 0.036f, Spring = 0.20f; // Spring: share of the ball's own pace a bat's middle gives back

		/// <summary>The bat is swung across the line: missing high or low matters, not to the side.</summary>
		private static bool CrossBat(ShotKind k) => k == ShotKind.Cut || k == ShotKind.LateCut || k == ShotKind.Pull || k == ShotKind.Sweep;

		/// <summary>
		/// The impact. The swing is the one that would send the ball exactly where the batter wants it, off the middle, on time.
		/// Then what really happens: bad timing turns the face and takes speed off the bat; a ball that moved meets the blade off its
		/// centre, where it has less spring and, on the round edge, flies off at an angle. Speed, direction and height all come out of that.
		/// </summary>
		public static ShotResult Resolve(ShotInput input, BallAtBat b, float window, float power, bool placer, System.Random rng)
		{
			var r = new ShotResult { Kind = ShotKind.Leave, Grade = Grade.Leave };
			if (!input.Swung) return r;
			float R() { return (float)rng.NextDouble(); }

			float reach = Mathf.Abs(b.LineOff);
			if (b.HardToHit) window *= 0.82f;
			if (reach > 0.75f) window *= 0.6f; // reaching for it
			r.Grade = GradeOf(input.ErrorMs, window);
			bool loft = input.Loft > 0.45f && !input.Block;
			r.Kind = input.Block ? ShotKind.Defence : KindFor(input.OffAngle, b.LengthM, loft, b.Spin);
			if (r.Grade == Grade.Miss) return r;

			float late = Mathf.Clamp(input.ErrorMs / (EdgeMs * Mathf.Max(0.1f, window)), -1f, 1f), off = Mathf.Abs(late); // -1 far too early .. 1 far too late
			Vector3 ball = b.Velocity.sqrMagnitude > 1f ? b.Velocity : new Vector3(0f, 1f, -b.Kmh / 3.6f * 0.80f);

			// ---- the stroke he means to play
			float angle = input.Block ? (R() + R() - 1f) * 28f : input.OffAngle, rise, speed;
			if (input.Block) { rise = -14f; speed = 2.5f + R() * 3.5f; }
			else
			{
				speed = (loft ? 34.5f : 31f) * Suitability(input.OffAngle, b) * power * Mathf.Lerp(0.95f, 1.05f, Mathf.InverseLerp(75f, 145f, b.Kmh));
				rise = loft ? Mathf.Lerp(24f, 37f, input.Loft) - (b.LengthM < 2.2f ? 8f : 0f) : 1.5f;
			}
			Vector3 wanted = Direction(angle, rise) * speed, push = wanted - ball, face = push.normalized;
			float batPace = push.magnitude / (1f + Spring) + Vector3.Dot(ball, face); // speed of the blade through the ball

			// ---- what the blade meets
			bool cross = string.IsNullOrEmpty(b.Stroke) ? CrossBat(r.Kind) : b.Stroke.StartsWith("Cut") || b.Stroke == "Upper_Cut" || b.Stroke == "Pull" || b.Stroke == "Hook" || b.Stroke.Contains("Sweep");
			float shaky = Mathf.Lerp(0.005f, 0.040f, Mathf.Pow(off, 1.5f)) * (input.Block ? 0.75f : 1f);
			float across = AiBrain.Gauss(rng) * shaky + (cross ? b.MissHigh : b.MissSide);            // + = top or outside edge
			float along = AiBrain.Gauss(rng) * (0.02f + 0.06f * off) + (cross ? b.MissSide : b.MissHigh) * 0.8f;
			if (Mathf.Abs(across) > HalfBlade + BallRadius * 0.75f || along < -0.22f) { r.Kind = ShotKind.Leave; return r; } // past the edge
			float spring = Mathf.Max(-0.15f, Spring - 6.5f * along * along - 25f * across * across);
			batPace *= input.Block ? 1f : 1f - 0.58f * Mathf.Pow(off, 1.9f);

			// ---- which way the face points
			float noise = (input.Block ? 4f : Mathf.Lerp(1.2f, 11f, off)) * (placer ? 0.5f : 1f);
			float yaw = AiBrain.Gauss(rng) * noise + (angle >= 0f ? 1f : -1f) * late * 9f;             // late: it runs behind where he aimed
			float pitch = AiBrain.Gauss(rng) * noise * 0.45f - late * (input.Block ? 3f : 7f);          // early: he is already swinging up
			float past = Mathf.Abs(across) - (HalfBlade - 0.016f);
			if (past > 0f)
			{
				r.Edge = true;
				float round = Mathf.Lerp(22f, 82f, Mathf.InverseLerp(0f, 0.016f + BallRadius * 0.75f, past)) * Mathf.Sign(across);
				if (cross) pitch += round; else yaw += round;
				batPace *= Mathf.Cos(round * Mathf.Deg2Rad);
			}
			Vector3 side = Vector3.Cross(Vector3.up, face).normalized;
			face = Quaternion.AngleAxis(-pitch, side) * face;                                           // tilts the face up
			face = Quaternion.AngleAxis(yaw, Vector3.up) * face;                                       // turns it to the off side

			// ---- off the bat
			float closing = Mathf.Max(1f, batPace - Vector3.Dot(ball, face));
			Vector3 o = ball + face * ((1f + spring) * closing);
			r.Contact = true;
			r.Speed = Mathf.Max(1.5f, o.magnitude);
			r.OffAngle = Mathf.Atan2(o.x, o.z) * Mathf.Rad2Deg;
			r.Elevation = Mathf.Asin(Mathf.Clamp(o.y / Mathf.Max(0.1f, o.magnitude), -1f, 1f)) * Mathf.Rad2Deg;
			// inside edge on to the stumps
			if (r.Edge && !cross && across < 0f && reach < 0.35f && Mathf.Abs(r.OffAngle) > 120f && R() < 0.35f) { r.ChopOn = true; r.OffAngle = 180f; r.Elevation = -3f; }
			return r;
		}

		/// <summary>x to the off side, y up, z back towards the bowler.</summary>
		private static Vector3 Direction(float offAngle, float rise)
		{
			float a = offAngle * Mathf.Deg2Rad, e = rise * Mathf.Deg2Rad;
			return new Vector3(Mathf.Sin(a) * Mathf.Cos(e), Mathf.Sin(e), Mathf.Cos(a) * Mathf.Cos(e));
		}
	}
}
