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
		Overcast,       // heavy grey cloud: soft light, the ball swings
		Night           // floodlights: the new ball swings a little more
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
			Weather = (WeatherType)Mathf.Clamp(PlayerPrefs.GetInt("cg_weather", 1), 0, 3);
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
				case WeatherType.Night: return "NIGHT";
				default: return "SUN & CLOUD";
			}
		}

		// ------------------------------------------------------------------ surface behaviour
		public struct Surface
		{
			public float PaceRestitution;   // vertical rebound for seamers (fraction of incoming vertical speed)
			public float SpinRestitution;   // vertical rebound for spinners
			public float Grip;              // friction between ball and pitch: turn, and pace lost at the bounce
			public float SeamDegrees;       // usual deviation when it lands on the seam (degrees)
			public float BounceVariation;   // random +/- variation of the rebound (uneven bounce)
			public float CrackChance;       // chance a ball hits a crack: big turn or keeps low / kicks
		}

		public static Surface CurrentSurface()
		{
			switch (Pitch)
			{
				case PitchType.Green:
					return new Surface { PaceRestitution = 0.66f, SpinRestitution = 0.62f, Grip = 0.36f,
						SeamDegrees = 2.6f, BounceVariation = 0.06f, CrackChance = 0f };
				case PitchType.Dusty:
					return new Surface { PaceRestitution = 0.51f, SpinRestitution = 0.60f, Grip = 0.58f,
						SeamDegrees = 0.9f, BounceVariation = 0.12f, CrackChance = 0.10f };
				case PitchType.Flat:
					return new Surface { PaceRestitution = 0.58f, SpinRestitution = 0.58f, Grip = 0.36f,
						SeamDegrees = 0.5f, BounceVariation = 0.02f, CrackChance = 0f };
				default:
					return new Surface { PaceRestitution = 0.60f, SpinRestitution = 0.60f, Grip = 0.42f,
						SeamDegrees = 1.4f, BounceVariation = 0.05f, CrackChance = 0.04f };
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
					case WeatherType.Night: return 1.15f;
					case WeatherType.Sunny: return 0.85f;
					default: return 1.0f;
				}
			}
		}
	}
}
