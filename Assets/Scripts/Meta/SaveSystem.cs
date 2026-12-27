using System;
using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Meta
{
	[Serializable] public class OwnedCard { public string Id; public int Level = 1; }
	[Serializable] public class StarEntry { public string Id; public int Stars; }

	[Serializable]
	public class SaveData
	{
		public int Version = 1;
		public int Coins = 1000;
		public int Xp;
		public List<OwnedCard> Owned = new List<OwnedCard>();
		public List<StarEntry> Stars = new List<StarEntry>();
		public string Batter = "bat_rayan";
		public string Bowler = "bowl_seam";
		public string Bat = "gear_club";
		public int DailyStreak;
		public string DailyClaimed = "";
		public string OneBallDate = "";
		public float OneBallBest;
		public int EndlessBest;
		public int TourRound;       // 0 = none running
		public int TourOvers = 2, TourSeed;
		public int Played, Won, Runs, WicketsTaken, Sixes, Fours, HighScore;
		public float LongestSix;
		public bool TutorialBat, TutorialBowl;
		public int BatView;         // where the batting camera stands (BatView)
		public bool Sound = true, Vibrate = true, HighQuality = true;
	}

	/// <summary>Everything the player keeps: coins, level, cards, stars. Stored on the device as JSON.</summary>
	public static class SaveSystem
	{
		private const string Key = "cg_save_v1";
		private static SaveData data;

		public static event Action Changed;

		public static SaveData Data { get { if (data == null) Load(); return data; } }

		private static void Load()
		{
			data = null;
			string json = PlayerPrefs.GetString(Key, "");
			if (!string.IsNullOrEmpty(json))
			{
				try { data = JsonUtility.FromJson<SaveData>(json); }
				catch (Exception e)
				{
					// Keep the unreadable save so it can be recovered, then start fresh
					PlayerPrefs.SetString(Key + "_broken", json);
					Debug.LogWarning("[SaveSystem] Save could not be read: " + e.Message);
				}
			}
			if (data == null) data = new SaveData();
			GrantUnlocked(null);
		}

		public static void Save()
		{
			PlayerPrefs.SetString(Key, JsonUtility.ToJson(Data));
			PlayerPrefs.Save();
			Changed?.Invoke();
		}

		// ------------------------------------------------------------------ level
		/// <summary>XP needed to go from this level to the next.</summary>
		public static int XpForLevel(int level) { return 80 + level * 40; }

		public static int Level { get { LevelProgress(out int l, out _, out _); return l; } }

		public static void LevelProgress(out int level, out int into, out int need)
		{
			level = 1;
			into = Data.Xp;
			while (into >= XpForLevel(level)) { into -= XpForLevel(level); level++; }
			need = XpForLevel(level);
		}

		// ------------------------------------------------------------------ cards
		public static bool Owns(string id) { return Data.Owned.Exists(o => o.Id == id); }

		public static int CardLevel(string id)
		{
			var o = Data.Owned.Find(x => x.Id == id);
			return o != null ? o.Level : 1;
		}

		/// <summary>Adds every card whose unlock level has been reached; new ones are appended to <paramref name="fresh"/>.</summary>
		private static void GrantUnlocked(List<PlayerCard> fresh)
		{
			int level = Level;
			foreach (var list in new[] { PlayerCatalog.Batters, PlayerCatalog.Bowlers })
				foreach (var c in list)
				{
					if (c.UnlockLevel > level || Owns(c.Id)) continue;
					Data.Owned.Add(new OwnedCard { Id = c.Id });
					fresh?.Add(c);
				}
		}

		/// <summary>A bat is owned once bought or once its level is reached.</summary>
		public static bool OwnsBat(BatCard b) { return b.UnlockLevel <= Level || Owns(b.Id); }

		public static bool BuyBat(BatCard b)
		{
			if (OwnsBat(b) || Data.Coins < b.Price) return false;
			Data.Coins -= b.Price;
			Data.Owned.Add(new OwnedCard { Id = b.Id });
			Save();
			return true;
		}

		public static bool Buy(PlayerCard c)
		{
			if (c == null || Owns(c.Id) || Data.Coins < c.Price) return false;
			Data.Coins -= c.Price;
			Data.Owned.Add(new OwnedCard { Id = c.Id });
			Save();
			return true;
		}

		public static bool Upgrade(PlayerCard c)
		{
			var o = c != null ? Data.Owned.Find(x => x.Id == c.Id) : null;
			if (o == null || o.Level >= PlayerCatalog.MaxCardLevel) return false;
			int cost = PlayerCatalog.UpgradeCost(o.Level);
			if (Data.Coins < cost) return false;
			Data.Coins -= cost;
			o.Level++;
			Save();
			return true;
		}

		public static List<PlayerCard> OwnedCards(bool batters)
		{
			return (batters ? PlayerCatalog.Batters : PlayerCatalog.Bowlers).FindAll(c => Owns(c.Id));
		}

		// ------------------------------------------------------------------ stars
		public static int StarsFor(string id) { var e = Data.Stars.Find(x => x.Id == id); return e != null ? e.Stars : 0; }

		public static int TotalStars { get { int n = 0; foreach (var e in Data.Stars) n += e.Stars; return n; } }

		/// <summary>Keeps the best result. Returns how many stars are new.</summary>
		public static int SetStars(string id, int stars)
		{
			if (string.IsNullOrEmpty(id) || stars <= 0) return 0;
			var e = Data.Stars.Find(x => x.Id == id);
			if (e == null) { e = new StarEntry { Id = id }; Data.Stars.Add(e); }
			int gained = Mathf.Max(0, stars - e.Stars);
			e.Stars = Mathf.Max(e.Stars, stars);
			return gained;
		}

		// ------------------------------------------------------------------ rewards
		/// <summary>Pays coins and XP and saves. Returns the players unlocked by levelling up.</summary>
		public static List<PlayerCard> Reward(int coins, int xp)
		{
			Data.Coins += Mathf.Max(0, coins);
			Data.Xp += Mathf.Max(0, xp);
			var fresh = new List<PlayerCard>();
			GrantUnlocked(fresh);
			Save();
			return fresh;
		}

		public static string Today => DateTime.Now.ToString("yyyy-MM-dd");
		public static readonly int[] DailyCoins = { 100, 150, 200, 300, 400, 500, 1000 };
		public static bool DailyReady => Data.DailyClaimed != Today;
		public static int DailyAmount => DailyCoins[Data.DailyStreak % DailyCoins.Length];

		/// <summary>A missed day pauses the track; it never resets it.</summary>
		public static int ClaimDaily()
		{
			if (!DailyReady) return 0;
			int amount = DailyAmount;
			Data.DailyStreak++;
			Data.DailyClaimed = Today;
			Reward(amount, 10);
			return amount;
		}
	}
}
