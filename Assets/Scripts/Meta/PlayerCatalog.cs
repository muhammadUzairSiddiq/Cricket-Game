using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Meta
{
	public enum Rarity { Common, Rare, Epic, Legend }

	public enum BatterPower
	{
		None,
		Finisher,   // more loft power in the last six balls of an innings
		Anchor,     // wider timing window, less power
		SpinHitter, // extra power against spin
		PaceHitter, // extra power against pace
		Placer,     // truer direction: finds the gap that was aimed at
		Opener,      // extra power in the first six balls of an innings
		AllRound    // bats only: a little more of everything
	}

	public enum BowlerPower
	{
		None,
		Express,    // more pace
		SwingKing,  // more movement in the air and off the seam
		YorkerAce,  // full balls are harder to hit
		TurnMaster, // more turn
		Miser,      // bigger perfect zone on the meter
		Partnership // harder to face right after a boundary
	}

	/// <summary>A player card. Stats are 0-100; an upgrade level adds a little to each.</summary>
	public class PlayerCard
	{
		public string Id, Name, Style, PowerText;
		public Rarity Rarity;
		public int UnlockLevel;   // free at this player level
		public int Price;         // or buy earlier with coins
		public bool LeftHanded;

		// batters
		public bool IsBatter;
		public int Power, Timing;
		public BatterPower Bat;

		// bowlers
		public string Prefab;
		public string Action;     // Resources/Bowling/<Action>: his own bowling action, once it has been made
		public int Pace, Movement, Control;
		public BowlerPower Bowl;
	}

	/// <summary>
	/// Every batter and bowler in the game. Bowlers share the seven bowling-action prefabs in
	/// Assets/Prefab/BOWLERS; a card changes the numbers, not the model. New players use invented names.
	/// </summary>
	public static class PlayerCatalog
	{
		public const int MaxCardLevel = 10;

		public static readonly List<PlayerCard> Batters = new List<PlayerCard>
		{
			Bat("bat_rayan", "Bobby Azam", "Right-hand all-round", 55, 58, BatterPower.None, "Steady in every situation", Rarity.Common, 1, 0),
			Bat("bat_zeeshan", "Fakhar Zamir", "Left-hand anchor", 46, 70, BatterPower.Anchor, "Wider timing window", Rarity.Common, 1, 0, true),
			Bat("bat_omar", "Rocky Sharma", "Right-hand opener", 62, 60, BatterPower.Opener, "+12% power in the first 6 balls", Rarity.Common, 3, 1500),
			Bat("bat_haris", "Hardy Pandya", "Right-hand spin hitter", 66, 60, BatterPower.SpinHitter, "+12% power against spin", Rarity.Rare, 6, 3500),
			Bat("bat_ayla", "Simmy Mandhana", "Right-hand opener", 66, 66, BatterPower.Opener, "+12% power in the first 6 balls", Rarity.Rare, 8, 4800),
			Bat("bat_kamran", "Abhi Sharma", "Left-hand pace hitter", 70, 58, BatterPower.PaceHitter, "+10% power against pace", Rarity.Rare, 9, 5500, true),
			Bat("bat_elias", "Joey Root", "Right-hand placer", 60, 74, BatterPower.Placer, "Shots go where you aim", Rarity.Rare, 12, 8000),
			Bat("bat_rohail", "Maha Jayawardene", "Right-hand finisher", 70, 72, BatterPower.Finisher, "+15% loft power in the last 6 balls", Rarity.Rare, 14, 10000),
			Bat("bat_danish", "Suri Yadav", "Right-hand finisher", 78, 64, BatterPower.Finisher, "+15% loft power in the last 6 balls", Rarity.Epic, 16, 14000),
			Bat("bat_tessa", "Bess Mooney", "Left-hand placer", 68, 80, BatterPower.Placer, "Shots go where you aim", Rarity.Epic, 19, 18000, true),
			Bat("bat_marcus", "Davy Warner", "Left-hand powerhouse", 86, 60, BatterPower.PaceHitter, "+10% power against pace", Rarity.Epic, 21, 22000, true),
			Bat("bat_dev", "Mahi Dhoni", "Right-hand spin hitter", 88, 72, BatterPower.SpinHitter, "+12% power against spin", Rarity.Epic, 24, 28000),
			Bat("bat_faris", "Vicky Kohli", "Right-hand master", 80, 82, BatterPower.Placer, "Shots go where you aim", Rarity.Legend, 27, 40000),
			Bat("bat_titan", "Chris Gale", "Right-hand legend", 95, 78, BatterPower.Finisher, "+15% loft power in the last 6 balls", Rarity.Legend, 34, 65000),
		};

		public static readonly List<PlayerCard> Bowlers = new List<PlayerCard>
		{
			Bowl("bowl_seam", "", "Seam Bowler", 55, 58, 60, BowlerPower.None, "Honest line and length", Rarity.Common, 1, 0),
			Bowl("bowl_off", "", "OFF Spinner", 50, 60, 62, BowlerPower.None, "Reliable off spin", Rarity.Common, 1, 0),
			Bowl("bowl_rswing", "", "R Swing Bowler", 66, 66, 56, BowlerPower.SwingKing, "+30% swing", Rarity.Common, 2, 1000),
			Bowl("bowl_orth", "", "Orthodox Spinner", 52, 64, 70, BowlerPower.Miser, "Bigger perfect zone", Rarity.Common, 4, 2000),
			Bowl("bowl_leg", "", "Leg Spinner", 54, 76, 54, BowlerPower.TurnMaster, "+35% turn", Rarity.Rare, 7, 4000),
			Bowl("bowl_lswing", "", "L Swing Bowler", 80, 76, 62, BowlerPower.SwingKing, "+30% swing", Rarity.Rare, 10, 6500),
			Bowl("bowl_mira", "Poonam Yadesh", "Leg Spinner", 62, 74, 66, BowlerPower.TurnMaster, "+35% turn", Rarity.Rare, 11, 7500),
			Bowl("bowl_wrist", "Shane Warner", "Leg Spinner", 56, 84, 58, BowlerPower.TurnMaster, "+35% turn", Rarity.Rare, 13, 9000),
			Bowl("bowl_grace", "Elly Perrie", "R Swing Bowler", 70, 82, 72, BowlerPower.SwingKing, "+30% swing", Rarity.Epic, 15, 12500),
			Bowl("bowl_bolt", "Jammy Bumrah", "R Swing Bowler", 90, 60, 56, BowlerPower.Express, "+7 km/h", Rarity.Epic, 18, 16000),
			Bowl("bowl_york", "Shah Afridi", "L Swing Bowler", 84, 72, 80, BowlerPower.YorkerAce, "Yorkers are very hard to hit", Rarity.Epic, 23, 25000),
			Bowl("bowl_kwame", "Kago Rabada", "L Swing Bowler", 93, 70, 66, BowlerPower.Express, "+7 km/h", Rarity.Epic, 26, 32000),
			Bowl("bowl_magic", "Mutty Muralitharan", "Leg Spinner", 64, 95, 72, BowlerPower.TurnMaster, "+35% turn", Rarity.Legend, 29, 42000),
			Bowl("bowl_storm", "Shoby Akhtar", "R Swing Bowler", 98, 82, 74, BowlerPower.Express, "+7 km/h", Rarity.Legend, 36, 70000),
		};

		/// <summary>Which exported action a bowler card uses (file names of docs/design/CLIP_CONTRACT.md).</summary>
		private static string ActionOf(string id)
		{
			switch (id)
			{
				case "bowl_seam": return "bowl_owen";
				case "bowl_off": return "bowl_bilal";
				case "bowl_rswing": return "bowl_callum";
				case "bowl_orth": return "bowl_nuwan";
				case "bowl_leg": return "bowl_sameer";
				case "bowl_lswing": return "bowl_tobias";
				case "bowl_wrist": return "bowl_kiran";
				case "bowl_bolt": return "bowl_zayn";
				case "bowl_york": return "bowl_idris";
				case "bowl_magic": return "bowl_mystic";
				case "bowl_storm": return "bowl_storm";
				case "bowl_kwame": return "bowl_kwame";
				case "bowl_mira": return "bowl_mira";
				case "bowl_grace": return "bowl_grace";
				default: return "";
			}
		}

		private static PlayerCard Bat(string id, string name, string style, int power, int timing, BatterPower p, string text,
			Rarity r, int level, int price, bool left = false)
		{
			return new PlayerCard { Id = id, Name = name, Style = style, Power = power, Timing = timing, Bat = p, PowerText = text,
				Rarity = r, UnlockLevel = level, Price = price, LeftHanded = left, IsBatter = true };
		}

		private static PlayerCard Bowl(string id, string name, string prefab, int pace, int move, int control, BowlerPower p, string text,
			Rarity r, int level, int price)
		{
			return new PlayerCard { Id = id, Name = string.IsNullOrEmpty(name) ? Gameplay.BowlerRoster.DisplayName(prefab) : name, Prefab = prefab, Action = ActionOf(id),
				Style = id == "bowl_wrist" ? "Right-arm wrist spin" : id == "bowl_magic" ? "Mystery spin" : StyleOf(prefab), Pace = pace, Movement = move, Control = control, Bowl = p, PowerText = text, Rarity = r, UnlockLevel = level,
				Price = price, LeftHanded = prefab.StartsWith("L Swing") || prefab == "Orthodox Spinner" };
		}

		private static string StyleOf(string prefab)
		{
			switch (prefab)
			{
				case "L Swing Bowler": return "Left-arm fast";
				case "R Swing Bowler": return "Right-arm fast";
				case "Seam Bowler": return "Right-arm fast-medium";
				case "Orthodox Spinner": return "Left-arm orthodox spin";
				case "Wrist Spinner": return "Wrist spin";
				case "Leg Spinner": return "Leg spin";
				case "OFF Spinner": return "Off spin";
				default: return prefab;
			}
		}

		public static bool IsSpin(PlayerCard c) { return c != null && c.Prefab != null && c.Prefab.EndsWith("Spinner"); }

		public static PlayerCard Find(string id)
		{
			foreach (var c in Batters) if (c.Id == id) return c;
			foreach (var c in Bowlers) if (c.Id == id) return c;
			return null;
		}

		/// <summary>Stat value at an upgrade level: +1.5 points per level, so a maxed card gains about 14.</summary>
		public static float Stat(int baseValue, int cardLevel) { return baseValue + (Mathf.Clamp(cardLevel, 1, MaxCardLevel) - 1) * 1.5f; }

		public static int UpgradeCost(int currentLevel)
		{
			int[] cost = { 150, 300, 600, 1100, 1900, 3200, 5200, 8000, 12000 };
			return currentLevel >= MaxCardLevel ? 0 : cost[Mathf.Clamp(currentLevel - 1, 0, cost.Length - 1)];
		}

		public static Color RarityColor(Rarity r)
		{
			switch (r)
			{
				case Rarity.Rare: return new Color(0.25f, 0.60f, 1f);
				case Rarity.Epic: return new Color(0.70f, 0.38f, 1f);
				case Rarity.Legend: return new Color(1f, 0.70f, 0.15f);
				default: return new Color(0.55f, 0.65f, 0.75f);
			}
		}
	}

	/// <summary>Invented opposition sides.</summary>
	public static class Teams
	{
		/// <summary>
		/// Shirt colour of a player (Tools/Blender/kit_designs.py; every player has his own). The rest of the side wears it when he plays in his
		/// own body, so the team looks like one team.
		/// </summary>
		public static Color ClubKit(string card)
		{
			switch (card)
			{
				case "bat_faris": return new Color(0.02f, 0.42f, 0.25f);
				case "bat_rayan": return new Color(0.06f, 0.61f, 0.60f);
				case "bat_omar": return new Color(0.12f, 0.31f, 0.82f);
				case "bat_zeeshan": return new Color(0.62f, 0.82f, 0.12f);
				case "bat_kamran": return new Color(0.96f, 0.44f, 0.10f);
				case "bat_marcus": return new Color(1.00f, 0.81f, 0.10f);
				case "bat_haris": return new Color(0.35f, 0.72f, 0.93f);
				case "bat_elias": return new Color(0.29f, 0.31f, 0.35f);
				case "bat_danish": return new Color(0.84f, 0.12f, 0.53f);
				case "bat_titan": return new Color(0.54f, 0.08f, 0.16f);
				case "bat_ayla": return new Color(1.00f, 0.48f, 0.40f);
				case "bat_tessa": return new Color(0.56f, 0.90f, 0.77f);
				case "bat_rohail": return new Color(0.72f, 0.28f, 0.12f);
				case "bat_dev": return new Color(0.96f, 0.93f, 0.29f);
				case "bowl_york": return new Color(0.04f, 0.35f, 0.24f);
				case "bowl_bolt": return new Color(0.09f, 0.27f, 0.78f);
				case "bowl_rswing": return new Color(0.85f, 0.63f, 0.12f);
				case "bowl_storm": return new Color(0.09f, 0.10f, 0.11f);
				case "bowl_kwame": return new Color(0.09f, 0.76f, 0.75f);
				case "bowl_lswing": return new Color(0.90f, 0.93f, 0.95f);
				case "bowl_grace": return new Color(0.93f, 0.44f, 0.57f);
				case "bowl_seam": return new Color(0.09f, 0.15f, 0.36f);
				case "bowl_off": return new Color(0.43f, 0.46f, 0.19f);
				case "bowl_orth": return new Color(0.48f, 0.20f, 0.84f);
				case "bowl_leg": return new Color(0.88f, 0.15f, 0.11f);
				case "bowl_mira": return new Color(0.72f, 0.61f, 0.91f);
				case "bowl_wrist": return new Color(0.43f, 0.07f, 0.19f);
				case "bowl_magic": return new Color(0.23f, 0.08f, 0.44f);
				default: return Color.white;
			}
		}

		public struct Team { public string Name, Short; public Color Kit; public string[] Stars; }

		public static readonly Team Mine = new Team { Name = "Green Hawks", Short = "GRH", Kit = new Color(1f, 1f, 1f) };

		/// <summary>The eight clubs of ROSTER_PLAN section 9. Any of them can be the opposition; Stars are the player cards who play for it.</summary>
		public static readonly Team[] All =
		{
			Club("Lahore Lancers", "LAH", "bat_faris", "bat_zeeshan", "bat_ayla", "bowl_york"),
			Club("Karachi Tides", "KAR", "bat_rayan", "bowl_storm", "bowl_off"),
			Club("Mumbai Monsoon", "MUM", "bowl_wrist", "bowl_leg", "bowl_mira", "bat_dev"),
			Club("Delhi Comets", "DEL", "bat_danish", "bat_haris", "bowl_magic"),
			Club("Dhaka Tigers XI", "DHA", "bat_titan", "bat_omar", "bowl_orth"),
			Club("London Foxes", "LON", "bat_elias", "bowl_rswing", "bowl_seam", "bowl_grace"),
			Club("Sydney Surge", "SYD", "bat_marcus", "bat_kamran", "bat_tessa", "bowl_lswing"),
			Club("Cape Town Kites", "CAP", "bowl_bolt", "bowl_kwame", "bat_rohail"),
		};

		private static Team Club(string name, string code, params string[] stars) => new Team { Name = name, Short = code, Kit = ClubKit(stars[0]), Stars = stars };

		public static Team Get(int i) { return All[((i % All.Length) + All.Length) % All.Length]; }

		/// <summary>The club for this number, or the next one that neither of the player's own two picks belongs to, so the kits never match.</summary>
		public static Team Against(int i, string batter, string bowler)
		{
			for (int k = 0; k < All.Length; k++)
			{
				var t = Get(i + k);
				if (System.Array.IndexOf(t.Stars, batter) < 0 && System.Array.IndexOf(t.Stars, bowler) < 0) return t;
			}
			return Get(i);
		}
	}
}
