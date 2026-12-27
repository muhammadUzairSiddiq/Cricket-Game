using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame.Match
{
	/// <summary>Decisions for computer batters and bowlers.</summary>
	public static class AiBrain
	{
		private static readonly float[] BatSigma = { 104f, 90f, 77f, 66f, 57f };

		public static float Gauss(System.Random r)
		{
			double u = 1.0 - r.NextDouble(), v = r.NextDouble();
			return (float)(System.Math.Sqrt(-2.0 * System.Math.Log(u)) * System.Math.Cos(2.0 * System.Math.PI * v));
		}

		/// <summary>
		/// An AI batter's shot. <paramref name="ballQuality"/> is 0-1: how good the delivery was (meter, control, variation).
		/// <paramref name="urgency"/> is runs needed per ball, about 1.2 when setting a total.
		/// </summary>
		public static ShotInput Bat(BallAtBat b, int difficulty, float ballQuality, float urgency, int wicketsLeft, System.Random rng)
		{
			float R() { return (float)rng.NextDouble(); }
			var s = new ShotInput();
			float attack = Mathf.Clamp01(0.30f + (urgency - 1f) * 0.42f + (wicketsLeft <= 1 ? -0.12f : 0f));

			if (Mathf.Abs(b.LineOff) > 0.62f && R() < 0.55f - attack * 0.4f) return s; // leave it

			s.Swung = true;
			float sigma = BatSigma[Mathf.Clamp(difficulty, 0, 4)] * Mathf.Lerp(0.82f, 1.32f, ballQuality);
			if (b.LengthM < 2.2f) sigma *= 1.15f;
			s.ErrorMs = Gauss(rng) * sigma;

			bool good = b.LengthM > 4.5f && b.LengthM < 8.5f && Mathf.Abs(b.LineOff) < 0.35f;
			if (R() < (good ? 0.34f : 0.12f) * (1f - attack)) { s.Block = true; s.ErrorMs *= 0.7f; return s; }

			if (b.LengthM > 8f) s.OffAngle = b.LineOff > 0.25f ? Mathf.Lerp(70f, 115f, R()) : -Mathf.Lerp(55f, 105f, R());
			else if (b.LineOff > 0.22f) s.OffAngle = Mathf.Lerp(8f, 75f, R());
			else if (b.LineOff < -0.1f) s.OffAngle = -Mathf.Lerp(25f, 125f, R());
			else s.OffAngle = Mathf.Lerp(-60f, 45f, R());

			float loftChance = 0.05f + attack * 0.62f;
			if (R() < loftChance) { s.Loft = 0.6f + R() * 0.4f; s.ErrorMs *= 1.08f; }
			return s;
		}

		public struct Ball { public float LengthM, LineOff, Speed01; public int DeliveryIndex; }

		/// <summary>Where and how an AI bowler bowls. Line is off-side positive.</summary>
		public static Ball Bowl(int difficulty, bool spin, int options, System.Random rng)
		{
			float R() { return (float)rng.NextDouble(); }
			var b = new Ball { DeliveryIndex = rng.Next(Mathf.Max(1, options)) };
			float roll = R();
			if (spin) b.LengthM = roll < 0.7f ? Mathf.Lerp(3.8f, 6.2f, R()) : Mathf.Lerp(2.4f, 7.6f, R());
			else if (roll < 0.10f + difficulty * 0.05f) b.LengthM = Mathf.Lerp(1.7f, 2.4f, R());      // yorker
			else if (roll < 0.34f + difficulty * 0.04f) b.LengthM = Mathf.Lerp(8.2f, 10.0f, R());     // short
			else if (roll < 0.78f) b.LengthM = Mathf.Lerp(5.2f, 7.8f, R());                          // good
			else b.LengthM = Mathf.Lerp(2.8f, 4.8f, R());                                            // full
			float wild = Mathf.Lerp(0.34f, 0.16f, difficulty / 4f);
			b.LineOff = 0.10f + Gauss(rng) * wild;
			b.Speed01 = Mathf.Clamp01(Mathf.Lerp(0.15f, 0.65f, difficulty / 4f) + (R() - 0.5f) * 0.5f);
			return b;
		}
	}
}
