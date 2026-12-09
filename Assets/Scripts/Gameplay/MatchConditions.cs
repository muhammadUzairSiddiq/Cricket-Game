using System;
using UnityEngine;

namespace CricketGame.Gameplay
{
	public enum PitchType
	{
		Standard,   // classic Test surface: hard, even bounce, a little for everyone
		Green,      // green top: grass covering, seam movement, extra pace and bounce
		Dusty,      // dry, cracked turner: grips and turns, bounce goes up and down off the cracks
		Flat        // batting road: true bounce, very little sideways movement
	}

	public enum WeatherType
	{
		Sunny,          // clear blue sky, hard light
		SunnyCloudy,    // broken cumulus with sunshine (default)
		Overcast        // heavy grey cloud: soft light, the ball swings
	}

	/// <summary>
	/// The conditions the next ball is bowled in: pitch surface and weather. Read by the ball physics
	/// (swing, seam, turn, bounce) and by the environment (sky, light, pitch textures).
	/// </summary>
	public static class MatchConditions
	{
		public static event Action Changed;

		public static PitchType Pitch { get; private set; } = PitchType.Standard;
		public static WeatherType Weather { get; private set; } = WeatherType.SunnyCloudy;

		public static void SetPitch(PitchType pitch)
		{
			if (Pitch == pitch) return;
			Pitch = pitch;
			PlayerPrefs.SetInt("cg_pitch", (int)pitch);
			Changed?.Invoke();
		}

		public static void SetWeather(WeatherType weather)
		{
			if (Weather == weather) return;
			Weather = weather;
			PlayerPrefs.SetInt("cg_weather", (int)weather);
			Changed?.Invoke();
		}

		public static void Load()
		{
			Pitch = (PitchType)Mathf.Clamp(PlayerPrefs.GetInt("cg_pitch", 0), 0, 3);
			Weather = (WeatherType)Mathf.Clamp(PlayerPrefs.GetInt("cg_weather", 1), 0, 2);
		}

		public static string PitchName(PitchType p)
		{
			switch (p)
			{
				case PitchType.Green: return "GREEN TOP";
				case PitchType.Dusty: return "DRY TURNER";
				case PitchType.Flat: return "FLAT ROAD";
				default: return "STANDARD";
			}
		}

		public static string WeatherName(WeatherType w)
		{
			switch (w)
			{
				case WeatherType.Sunny: return "SUNNY";
				case WeatherType.Overcast: return "OVERCAST";
				default: return "SUN & CLOUD";
			}
		}

		// ------------------------------------------------------------------ surface behaviour
		public struct Surface
		{
			public float PaceRestitution;   // vertical rebound for seamers (fraction of incoming vertical speed)
			public float SpinRestitution;   // vertical rebound for spinners
			public float PaceKeep;          // horizontal speed kept by a seamer at the bounce (skid)
			public float SpinKeep;          // horizontal speed kept by a spinner (grip)
			public float SeamDegrees;       // max deviation off the seam (degrees)
			public float TurnDegrees;       // typical spin turn (degrees)
			public float BounceVariation;   // random +/- variation of the rebound (uneven bounce)
			public float CrackChance;       // chance a ball hits a crack: big turn or keeps low / kicks
		}

		public static Surface CurrentSurface()
		{
			switch (Pitch)
			{
				case PitchType.Green:
					return new Surface { PaceRestitution = 0.95f, SpinRestitution = 0.78f, PaceKeep = 0.90f, SpinKeep = 0.82f,
						SeamDegrees = 2.6f, TurnDegrees = 2.8f, BounceVariation = 0.06f, CrackChance = 0f };
				case PitchType.Dusty:
					return new Surface { PaceRestitution = 0.74f, SpinRestitution = 0.80f, PaceKeep = 0.84f, SpinKeep = 0.74f,
						SeamDegrees = 0.9f, TurnDegrees = 7.5f, BounceVariation = 0.12f, CrackChance = 0.18f };
				case PitchType.Flat:
					return new Surface { PaceRestitution = 0.84f, SpinRestitution = 0.74f, PaceKeep = 0.89f, SpinKeep = 0.80f,
						SeamDegrees = 0.5f, TurnDegrees = 3.0f, BounceVariation = 0.02f, CrackChance = 0f };
				default:
					return new Surface { PaceRestitution = 0.86f, SpinRestitution = 0.76f, PaceKeep = 0.88f, SpinKeep = 0.78f,
						SeamDegrees = 1.4f, TurnDegrees = 4.8f, BounceVariation = 0.05f, CrackChance = 0.04f };
			}
		}

		/// <summary>Swing multiplier for the air: overcast, humid days swing the most.</summary>
		public static float SwingFactor
		{
			get
			{
				switch (Weather)
				{
					case WeatherType.Overcast: return 1.35f;
					case WeatherType.Sunny: return 0.85f;
					default: return 1.0f;
				}
			}
		}
	}
}
