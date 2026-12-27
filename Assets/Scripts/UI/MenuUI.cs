using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using CricketGame.Audio;
using CricketGame.Match;
using CricketGame.Meta;

namespace CricketGame.UI
{
	/// <summary>Main menu with five tabs: Home, Career, Modes, Team, Settings. Built in code, over the live stadium.</summary>
	public class MenuUI : MonoBehaviour
	{
		private enum Tab { Home, Career, Modes, Team, Settings }

		private RectTransform safe, body, top, tabs, modal;
		private Tab tab = Tab.Home;
		private bool teamBatters = true;
		private int quickOvers = 2, quickDiff = 1;
		private bool quickBat = true;
		private MatchManager match;
		private MatchConfig lastStarted;

		private static readonly string[] DiffNames = { "EASY", "MEDIUM", "HARD", "PRO", "LEGEND" };

		private void Start()
		{
			match = MatchManager.Instance;
			UiKit.MakeCanvas("Menu", transform, 30, out safe);
			top = HudStyle.Rect("Top", safe).Strip(true, 0, 130);
			body = HudStyle.Rect("Body", safe);
			Layout();
			tabs = HudStyle.Rect("Tabs", safe).Strip(false, 0, 150);
			modal = HudStyle.Rect("Modal", safe).Stretch();
			var hud = GetComponent<MatchHud>();
			hud.OnHome = () => Open(Tab.Home);
			hud.OnAgain = Play;
			hud.OnNext = PlayNext;
			Open(Tab.Home);
			if (SaveSystem.DailyReady && SaveSystem.Data.Played > 0) DailyPopup();
		}

		private bool wide;

		/// <summary>On its side the pages keep to a column in the middle, so that rows do not grow too long to read.</summary>
		private void Layout()
		{
			wide = UiKit.Wide;
			body.Stretch(0, 0, 130, 150);
			body.anchorMin = new Vector2(wide ? 0.14f : 0f, 0f); body.anchorMax = new Vector2(wide ? 0.86f : 1f, 1f);
		}

		private void Open(Tab t)
		{
			tab = t;
			safe.gameObject.SetActive(true);
			UiKit.Clear(modal); modal.gameObject.SetActive(false);
			Rebuild();
		}

		private void Rebuild()
		{
			BuildTop(); BuildTabs();
			UiKit.Clear(body);
			switch (tab)
			{
				case Tab.Home: Home(); break;
				case Tab.Career: Career(); break;
				case Tab.Modes: Modes(); break;
				case Tab.Team: Team(); break;
				default: Settings(); break;
			}
		}

		private void Play(MatchConfig c)
		{
			lastStarted = c;
			safe.gameObject.SetActive(false);
			match.Begin(c);
		}

		private void PlayNext()
		{
			var c = lastStarted;
			if (c != null && c.Tournament) Play(LevelCatalog.TournamentRound(SaveSystem.Data.TourRound - 1, SaveSystem.Data.TourOvers, SaveSystem.Data.TourSeed));
			else if (c != null && c.CareerLevel >= 0) Play(LevelCatalog.Career(Mathf.Min(LevelCatalog.CareerLevels - 1, c.CareerLevel + 1)));
			else Open(Tab.Home);
		}

		// ------------------------------------------------------------------ frame
		private void BuildTop()
		{
			UiKit.Clear(top);
			HudStyle.AddImage(HudStyle.Rect("Bg", top).Stretch(-60, -60, -300, 0), UiKit.Navy, null, 0.3f);
			SaveSystem.LevelProgress(out int lv, out int into, out int need);
			var badge = HudStyle.Rect("Level", top).Place(new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(28, 0), new Vector2(92, 92));
			HudStyle.AddImage(badge, new Color(0.2f, 0.55f, 0.95f), HudStyle.Circle, 1f, false);
			UiKit.Label(badge, lv.ToString(), 52, Color.white, 0.1f, 0.1f, 0.9f, 0.9f, TextAlignmentOptions.Center, true);
			UiKit.Label(top, "LEVEL", 26, HudStyle.TextDim, 0.145f, 0.5f, 0.4f, 0.85f, TextAlignmentOptions.Left);
			var track = HudStyle.Rect("Xp", top).Box(0.135f, 0.28f, 0.40f, 0.44f);
			HudStyle.AddImage(track, UiKit.CardLight, null, 3f, false);
			HudStyle.AddImage(HudStyle.Rect("Fill", track).Box(0, 0, Mathf.Max(0.06f, into / (float)need), 1), new Color(0.35f, 0.75f, 1f), null, 3f, false);
			UiKit.StarImage(top, true).rectTransform.Place(new Vector2(0.46f, 0.5f), new Vector2(0, 0.5f), Vector2.zero, new Vector2(56, 56));
			UiKit.Label(top, SaveSystem.TotalStars.ToString(), 44, Color.white, 0.525f, 0.1f, 0.66f, 0.9f, TextAlignmentOptions.Left, true);
			var coin = HudStyle.Rect("Coin", top).Place(new Vector2(0.68f, 0.5f), new Vector2(0, 0.5f), Vector2.zero, new Vector2(52, 52));
			HudStyle.AddImage(coin, HudStyle.Gold, HudStyle.Circle, 1f, false);
			UiKit.Label(coin, "C", 34, UiKit.Dark, 0, 0, 1, 1, TextAlignmentOptions.Center, true);
			UiKit.Label(top, SaveSystem.Data.Coins.ToString("N0"), 44, HudStyle.Gold, 0.74f, 0.1f, 0.98f, 0.9f, TextAlignmentOptions.Left, true);
		}

		private void BuildTabs()
		{
			UiKit.Clear(tabs);
			HudStyle.AddImage(HudStyle.Rect("Bg", tabs).Stretch(-60, -60, 0, -300), UiKit.Navy, null, 0.3f);
			var names = (Tab[])Enum.GetValues(typeof(Tab));
			for (int i = 0; i < names.Length; i++)
			{
				var t = names[i];
				var b = UiKit.Btn(tabs, t.ToString().ToUpperInvariant(), 34, t == tab ? HudStyle.Gold : UiKit.Card, () => Open(t), out _);
				((RectTransform)b.transform).Box(i / 5f, 0.12f, (i + 1) / 5f, 0.88f, 7);
			}
		}

		// ------------------------------------------------------------------ home
		private void Home()
		{
			HudStyle.AddImage(HudStyle.Rect("Title Shade", body).Box(-0.5f, 0.752f, 1.5f, 1.02f), new Color(0.015f, 0.03f, 0.07f, 0.62f), null, 0.3f);
			UiKit.Label(body, "CRICKET", 200, Color.white, 0.05f, 0.80f, 0.95f, 0.97f, TextAlignmentOptions.Center, true);
			UiKit.Label(body, "BAT.  BOWL.  FINISH IT.", 46, HudStyle.Gold, 0.05f, 0.765f, 0.95f, 0.805f);

			int n = Mathf.Min(LevelCatalog.CareerReached, LevelCatalog.CareerLevels - 1);
			var lvl = LevelCatalog.Career(n);
			var play = UiKit.Btn(body, "", 60, HudStyle.Gold, () => Play(LevelCatalog.Career(n)), out _);
			var pr = ((RectTransform)play.transform).Box(0.05f, 0.40f, 0.95f, 0.565f);
			UiKit.Label(pr, "PLAY", 128, UiKit.Dark, 0.05f, 0.34f, 0.95f, 0.96f, TextAlignmentOptions.Center, true);
			UiKit.Label(pr, $"LEVEL {n + 1}: {lvl.Title}", 38, UiKit.Dark, 0.05f, 0.08f, 0.95f, 0.34f);

			Tile("QUICK MATCH", "1 to 20 overs", 0.05f, 0.215f, 0.49f, 0.385f, QuickModal);
			Tile("QUICK TASKS", "Chases and defends", 0.51f, 0.215f, 0.95f, 0.385f, () => TaskModal("QUICK TASKS", LevelCatalog.Tasks));
			Tile("BARRIER BLITZ", "Six-hitting obstacles", 0.05f, 0.03f, 0.49f, 0.20f, () => TaskModal("BARRIER BLITZ", LevelCatalog.Barriers));
			Tile("CUP", SaveSystem.Data.TourRound > 0 ? "Next: " + LevelCatalog.RoundNames[Mathf.Clamp(SaveSystem.Data.TourRound - 1, 0, 2)] : "Three rounds to the title", 0.51f, 0.03f, 0.95f, 0.20f, Cup);

			if (SaveSystem.DailyReady)
				((RectTransform)UiKit.Btn(body, $"DAILY REWARD  +{SaveSystem.DailyAmount}", 42, HudStyle.Green, DailyPopup, out _).transform).Box(0.18f, wide ? 0.58f : 0.585f, 0.82f, wide ? 0.665f : 0.635f);
		}

		private void Tile(string title, string text, float x0, float y0, float x1, float y1, Action go)
		{
			var b = UiKit.Btn(body, "", 40, UiKit.Card, go, out _);
			var r = ((RectTransform)b.transform).Box(x0, y0, x1, y1);
			HudStyle.AddImage(HudStyle.Rect("Accent", r).Box(0.06f, 0.80f, 0.30f, 0.84f), HudStyle.Gold, null, 6f, false);
			UiKit.Label(r, title, 58, Color.white, 0.06f, 0.38f, 0.96f, 0.76f, TextAlignmentOptions.Left, true);
			UiKit.Label(r, text, 32, HudStyle.TextDim, 0.06f, 0.12f, 0.96f, 0.38f, TextAlignmentOptions.Left);
		}

		private void Cup()
		{
			if (SaveSystem.Data.TourRound > 0) { Play(LevelCatalog.TournamentRound(SaveSystem.Data.TourRound - 1, SaveSystem.Data.TourOvers, SaveSystem.Data.TourSeed)); return; }
			var p = Modal("THE CUP", 0.32f, 0.68f);
			UiKit.Label(p, "Win three knockout matches in a row. Lose once and you are out.", 40, Color.white, 0.06f, 0.58f, 0.94f, 0.80f, TextAlignmentOptions.Center, false, true);
			int[] overs = { 1, 2, 5 };
			for (int i = 0; i < 3; i++)
			{
				int o = overs[i];
				((RectTransform)UiKit.Btn(p, LevelCatalog.Plural(o, "OVER").Replace("OVERs", "OVERS"), 50, HudStyle.Gold, () =>
				{
					SaveSystem.Data.TourRound = 1; SaveSystem.Data.TourOvers = o; SaveSystem.Data.TourSeed = UnityEngine.Random.Range(0, 1000);
					SaveSystem.Save();
					Cup();
				}, out _).transform).Box(0.05f + i * 0.305f, 0.28f, 0.34f + i * 0.305f, 0.50f);
			}
		}

		// ------------------------------------------------------------------ modals
		private RectTransform Modal(string title, float y0, float y1)
		{
			UiKit.Clear(modal);
			modal.gameObject.SetActive(true);
			HudStyle.AddImage(HudStyle.Rect("Shade", modal).Stretch(-400, -400, -400, -400), HudStyle.Backdrop, null, 0.3f);
			if (wide) { y0 = Mathf.Max(0.03f, y0 * 1.6f - 0.3f); y1 = 1f - y0; } // less height, so take more of it
			var p = UiKit.Panel(modal, UiKit.Card, 0.6f).rectTransform.Box(wide ? 0.2f : 0.04f, y0, wide ? 0.8f : 0.96f, y1);
			UiKit.Label(p, title, 72, HudStyle.Gold, 0.05f, 1f - (wide ? 0.10f : 0.065f) / (y1 - y0), 0.80f, 1f - 0.008f / (y1 - y0), TextAlignmentOptions.Left, true);
			var x = UiKit.Btn(p, "X", 48, UiKit.CardLight, CloseModal, out _);
			((RectTransform)x.transform).Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-22, -22), new Vector2(92, 92));
			return p;
		}

		private void CloseModal() { UiKit.Clear(modal); modal.gameObject.SetActive(false); Rebuild(); }

		private void QuickModal()
		{
			var p = Modal("QUICK MATCH", 0.20f, 0.80f);
			UiKit.Label(p, "OVERS", 34, HudStyle.TextDim, 0.05f, 0.80f, 0.95f, 0.85f, TextAlignmentOptions.Left);
			int[] ov = { 1, 2, 5, 10, 20 };
			for (int i = 0; i < ov.Length; i++)
			{
				int o = ov[i];
				((RectTransform)UiKit.Btn(p, o.ToString(), 58, o == quickOvers ? HudStyle.Gold : UiKit.CardLight, () => { quickOvers = o; QuickModal(); }, out _).transform).Box(0.05f + i * 0.18f, 0.67f, 0.05f + (i + 1) * 0.18f, 0.79f, 5);
			}
			UiKit.Label(p, "DIFFICULTY", 34, HudStyle.TextDim, 0.05f, 0.59f, 0.95f, 0.64f, TextAlignmentOptions.Left);
			for (int i = 0; i < DiffNames.Length; i++)
			{
				int k = i;
				((RectTransform)UiKit.Btn(p, DiffNames[i], 34, i == quickDiff ? HudStyle.Gold : UiKit.CardLight, () => { quickDiff = k; QuickModal(); }, out _).transform).Box(0.05f + i * 0.18f, 0.47f, 0.05f + (i + 1) * 0.18f, 0.58f, 5);
			}
			UiKit.Label(p, "YOU START WITH", 34, HudStyle.TextDim, 0.05f, 0.39f, 0.95f, 0.44f, TextAlignmentOptions.Left);
			((RectTransform)UiKit.Btn(p, "BAT", 50, quickBat ? HudStyle.Gold : UiKit.CardLight, () => { quickBat = true; QuickModal(); }, out _).transform).Box(0.05f, 0.27f, 0.5f, 0.38f, 5);
			((RectTransform)UiKit.Btn(p, "BALL", 50, !quickBat ? HudStyle.Gold : UiKit.CardLight, () => { quickBat = false; QuickModal(); }, out _).transform).Box(0.5f, 0.27f, 0.95f, 0.38f, 5);
			((RectTransform)UiKit.Btn(p, "START", 84, HudStyle.Green, () => Play(LevelCatalog.Quick(quickOvers, quickDiff, quickBat)), out _).transform).Box(0.05f, 0.04f, 0.95f, 0.22f);
		}

		private void TaskModal(string title, List<MatchConfig> list)
		{
			var p = Modal(title, 0.05f, 0.95f);
			var area = HudStyle.Rect("Area", p).Box(0, 0.015f, 1, 0.915f);
			var content = UiKit.ScrollList(area, 16, 30);
			int stars = 0;
			foreach (var c in list) stars += SaveSystem.StarsFor(c.Id);
			for (int i = 0; i < list.Count; i++)
			{
				var c = list[i];
				int need = Mathf.Max(0, (i / 4) * 5);   // each block of four opens at 5 more stars from this list
				bool open = stars >= need;
				TaskRow(content, $"{i + 1}. {c.Title}", open ? (string.IsNullOrEmpty(c.Story) ? "" : c.Story + " ") + LevelCatalog.Describe(c) : $"Opens at {need} stars from this list", SaveSystem.StarsFor(c.Id), open, () => Play(c));
			}
		}

		private static void TaskRow(Transform list, string title, string text, int stars, bool open, Action go)
		{
			var b = UiKit.Btn(list, "", 40, open ? UiKit.CardLight : new Color(0.07f, 0.09f, 0.14f), go, out _);
			b.interactable = open;
			var r = ((RectTransform)b.transform).Fixed(196);
			UiKit.Label(r, title, 52, open ? Color.white : HudStyle.Disabled, 0.035f, 0.60f, 0.72f, 0.95f, TextAlignmentOptions.Left, true);
			UiKit.Label(r, text, 32, open ? HudStyle.TextDim : HudStyle.Disabled, 0.035f, 0.06f, 0.965f, 0.58f, TextAlignmentOptions.TopLeft, false, true);
			UiKit.Stars(r, stars, 0.74f, 0.60f, 0.97f, 0.95f);
		}

		private void DailyPopup()
		{
			if (!SaveSystem.DailyReady) return;
			var p = Modal("DAILY REWARD", 0.33f, 0.67f);
			int day = SaveSystem.Data.DailyStreak % SaveSystem.DailyCoins.Length;
			for (int i = 0; i < 7; i++)
			{
				var c = UiKit.Panel(p, i == day ? HudStyle.Gold : i < day ? new Color(0.12f, 0.35f, 0.22f) : UiKit.CardLight).rectTransform.Box(0.04f + i * 0.132f, 0.40f, 0.04f + (i + 1) * 0.132f, 0.76f, 5);
				var tc = i == day ? UiKit.Dark : Color.white;
				UiKit.Label(c, "DAY " + (i + 1), 26, tc, 0.05f, 0.62f, 0.95f, 0.95f);
				UiKit.Label(c, SaveSystem.DailyCoins[i].ToString(), 38, tc, 0.05f, 0.12f, 0.95f, 0.62f, TextAlignmentOptions.Center, true);
			}
			((RectTransform)UiKit.Btn(p, "COLLECT", 68, HudStyle.Green, () => { SaveSystem.ClaimDaily(); GameAudio.Coin(); CloseModal(); }, out _).transform).Box(0.1f, 0.08f, 0.9f, 0.33f);
		}

		// ------------------------------------------------------------------ career
		private void Career()
		{
			Shade();
			UiKit.Label(body, "CAREER", 90, Color.white, 0.05f, 0.925f, 0.6f, 0.995f, TextAlignmentOptions.Left, true);
			int reached = LevelCatalog.CareerReached;
			UiKit.Label(body, $"{reached} / {LevelCatalog.CareerLevels}", 48, HudStyle.Gold, 0.6f, 0.93f, 0.95f, 0.99f, TextAlignmentOptions.Right, true);
			var area = HudStyle.Rect("Area", body).Box(0, 0, 1, 0.92f);
			var content = UiKit.ScrollList(area, 16, 30);
			for (int i = 0; i < LevelCatalog.CareerLevels; i++)
			{
				int k = i;
				var c = LevelCatalog.Career(i);
				TaskRow(content, $"{i + 1}. {c.Title}", i <= reached ? $"{c.Story}  {DiffNames[Mathf.Clamp(c.Difficulty, 0, 4)]}.  +{c.Coins} coins" : "Finish the level before this one", SaveSystem.StarsFor(c.Id), i <= reached, () => Play(LevelCatalog.Career(k)));
			}
			// start with the current level in view
			content.anchoredPosition = new Vector2(0, Mathf.Max(0, reached - 1) * 212f);
		}

		private void Shade() { HudStyle.AddImage(HudStyle.Rect("Shade", body).Stretch(-900, -900, 0, 0), new Color(0.015f, 0.03f, 0.07f, 0.86f), null, 0.3f); }

		// ------------------------------------------------------------------ modes
		private void Modes()
		{
			Shade();
			var content = UiKit.ScrollList(body, 18, 30);
			ModeRow(content, "QUICK MATCH", "1, 2, 5, 10 or 20 overs a side", QuickModal);
			ModeRow(content, "SUPER OVER", "Six balls each. Highest score wins", () => Play(LevelCatalog.Quick(1, quickDiff, true)));
			ModeRow(content, "QUICK TASKS", "Nine down, 30 needed. Can you do it?", () => TaskModal("QUICK TASKS", LevelCatalog.Tasks));
			ModeRow(content, "BARRIER BLITZ", "Clear walls, rings and moving gates", () => TaskModal("BARRIER BLITZ", LevelCatalog.Barriers));
			ModeRow(content, "THE CUP", "Quarter-final, semi-final, final", Cup);
			ModeRow(content, "ENDLESS", $"One wicket. Best: {SaveSystem.Data.EndlessBest} runs", () => Play(LevelCatalog.Endless()));
			bool done = SaveSystem.Data.OneBallDate == SaveSystem.Today;
			ModeRow(content, "ONE-BALL DAILY", done ? $"Played today. Best: {SaveSystem.Data.OneBallBest:0.0} m" : "One ball a day. Longest hit counts", done ? (Action)null : () => Play(LevelCatalog.OneBall()));
			ModeRow(content, "BATTING NETS", "Practise your timing", () => Play(LevelCatalog.Nets(true)));
			ModeRow(content, "BOWLING NETS", "Try every bowler and delivery", () => Play(LevelCatalog.Nets(false)));
		}

		private static void ModeRow(Transform list, string title, string text, Action go)
		{
			var b = UiKit.Btn(list, "", 40, UiKit.CardLight, go, out _);
			b.interactable = go != null;
			var r = ((RectTransform)b.transform).Fixed(168);
			HudStyle.AddImage(HudStyle.Rect("Accent", r).Box(0, 0.2f, 0.012f, 0.8f), HudStyle.Gold, null, 6f, false);
			UiKit.Label(r, title, 60, Color.white, 0.05f, 0.46f, 0.95f, 0.92f, TextAlignmentOptions.Left, true);
			UiKit.Label(r, text, 34, HudStyle.TextDim, 0.05f, 0.10f, 0.95f, 0.46f, TextAlignmentOptions.Left);
		}

		// ------------------------------------------------------------------ team
		private void Team()
		{
			Shade();
			((RectTransform)UiKit.Btn(body, "BATTERS", 52, teamBatters && !teamBats ? HudStyle.Gold : UiKit.CardLight, () => { teamBatters = true; teamBats = false; Rebuild(); }, out _).transform).Box(0.035f, 0.925f, 0.335f, 0.99f);
			((RectTransform)UiKit.Btn(body, "BOWLERS", 52, !teamBatters && !teamBats ? HudStyle.Gold : UiKit.CardLight, () => { teamBatters = false; teamBats = false; Rebuild(); }, out _).transform).Box(0.35f, 0.925f, 0.65f, 0.99f);
			((RectTransform)UiKit.Btn(body, "BATS", 52, teamBats ? HudStyle.Gold : UiKit.CardLight, () => { teamBats = true; Rebuild(); }, out _).transform).Box(0.665f, 0.925f, 0.965f, 0.99f);
			var content = UiKit.ScrollList(HudStyle.Rect("Area", body).Box(0, 0, 1, 0.915f), 18, 30);
			if (teamBats) { foreach (var b in BatCatalog.All) BatRow(content, b); return; }
			foreach (var c in teamBatters ? PlayerCatalog.Batters : PlayerCatalog.Bowlers) PlayerRow(content, c);
		}

		private bool teamBats;

		private void BatRow(Transform list, BatCard b)
		{
			var d = SaveSystem.Data;
			bool owned = SaveSystem.OwnsBat(b), chosen = BatCatalog.Find(d.Bat) == b;
			var row = UiKit.Panel(list, owned ? UiKit.CardLight : UiKit.Card, 0.8f).rectTransform.Fixed(250);
			var rar = PlayerCatalog.RarityColor(b.Rarity);
			HudStyle.AddImage(HudStyle.Rect("Rarity", row).Box(0, 0.08f, 0.012f, 0.92f), rar, null, 6f, false);
			var tex = Resources.Load<Texture2D>("Gear/Bat_" + b.Look + "_icon");
			if (tex != null)
			{
				var img = HudStyle.Rect("Bat", row).Box(0.03f, 0.05f, 0.25f, 0.95f).gameObject.AddComponent<RawImage>();
				img.texture = tex; img.raycastTarget = false;
				if (!owned) img.color = new Color(0.45f, 0.48f, 0.55f);
			}
			UiKit.Label(row, b.Name, 50, Color.white, 0.275f, 0.70f, 0.75f, 0.96f, TextAlignmentOptions.Left, true);
			UiKit.Label(row, b.Rarity.ToString().ToUpperInvariant(), 34, rar, 0.72f, 0.72f, 0.97f, 0.95f, TextAlignmentOptions.Right, true);
			UiKit.Label(row, b.PowerText, 32, rar, 0.275f, 0.42f, 0.97f, 0.70f, TextAlignmentOptions.Left);
			if (owned)
			{
				var pick = UiKit.Btn(row, chosen ? "SELECTED" : "SELECT", 34, chosen ? HudStyle.Gold : UiKit.Card, () => { d.Bat = b.Id; SaveSystem.Save(); Keep(); }, out _);
				((RectTransform)pick.transform).Box(0.275f, 0.08f, 0.62f, 0.36f);
				return;
			}
			UiKit.Label(row, $"FREE AT LEVEL {b.UnlockLevel}", 28, HudStyle.TextDim, 0.275f, 0.08f, 0.60f, 0.36f, TextAlignmentOptions.Left);
			var buy = UiKit.Btn(row, $"BUY {b.Price:N0}", 36, HudStyle.Green, () => { if (SaveSystem.BuyBat(b)) GameAudio.Coin(); Keep(); }, out _);
			((RectTransform)buy.transform).Box(0.62f, 0.08f, 0.97f, 0.36f);
			buy.interactable = d.Coins >= b.Price;
		}

		private void PlayerRow(Transform list, PlayerCard c)
		{
			var d = SaveSystem.Data;
			bool owned = SaveSystem.Owns(c.Id);
			int lv = SaveSystem.CardLevel(c.Id);
			bool chosen = (c.IsBatter ? d.Batter : d.Bowler) == c.Id;
			var row = UiKit.Panel(list, owned ? UiKit.CardLight : UiKit.Card, 0.8f).rectTransform.Fixed(286);
			var rar = PlayerCatalog.RarityColor(c.Rarity);
			HudStyle.AddImage(HudStyle.Rect("Rarity", row).Box(0, 0.08f, 0.012f, 0.92f), rar, null, 6f, false);

			var frame = HudStyle.Rect("Portrait", row).Box(0.03f, 0.10f, 0.25f, 0.90f);
			HudStyle.AddImage(frame, new Color(rar.r * 0.35f, rar.g * 0.35f, rar.b * 0.35f, 1f), null, 1f, false);
			var tex = Portrait(c);
			if (tex != null)
			{
				var img = HudStyle.Rect("Face", frame).Stretch(8, 8, 8, 8).gameObject.AddComponent<RawImage>();
				img.texture = tex; img.raycastTarget = false;
				if (!owned) img.color = new Color(0.35f, 0.38f, 0.45f);
			}

			UiKit.Label(row, c.Name, 48, Color.white, 0.275f, 0.76f, 0.80f, 0.97f, TextAlignmentOptions.Left, true);
			UiKit.Label(row, owned ? "LV " + lv : c.Rarity.ToString().ToUpperInvariant(), 34, owned ? HudStyle.Gold : rar, 0.80f, 0.77f, 0.97f, 0.96f, TextAlignmentOptions.Right, true);
			UiKit.Label(row, c.Style, 30, HudStyle.TextDim, 0.275f, 0.63f, 0.97f, 0.77f, TextAlignmentOptions.Left);
			UiKit.Label(row, c.PowerText, 32, rar, 0.275f, 0.49f, 0.97f, 0.64f, TextAlignmentOptions.Left);
			if (c.IsBatter) { StatBar(row, "POWER", c.Power, lv, 0); StatBar(row, "TIMING", c.Timing, lv, 1); }
			else { StatBar(row, "PACE", c.Pace, lv, 0); StatBar(row, "MOVE", c.Movement, lv, 1); StatBar(row, "CONTROL", c.Control, lv, 2); }

			if (!owned)
			{
				UiKit.Label(row, $"FREE AT LEVEL {c.UnlockLevel}", 28, HudStyle.TextDim, 0.275f, 0.05f, 0.60f, 0.24f, TextAlignmentOptions.Left);
				var buy = UiKit.Btn(row, $"BUY {c.Price:N0}", 36, HudStyle.Green, () => { if (SaveSystem.Buy(c)) GameAudio.Coin(); Keep(); }, out _);
				((RectTransform)buy.transform).Box(0.62f, 0.05f, 0.97f, 0.25f);
				buy.interactable = d.Coins >= c.Price;
				return;
			}
			var pick = UiKit.Btn(row, chosen ? "SELECTED" : "SELECT", 34, chosen ? HudStyle.Gold : UiKit.Card, () =>
			{
				if (c.IsBatter) d.Batter = c.Id; else d.Bowler = c.Id;
				SaveSystem.Save(); Keep();
			}, out _);
			((RectTransform)pick.transform).Box(0.275f, 0.05f, 0.58f, 0.25f);
			bool max = lv >= PlayerCatalog.MaxCardLevel;
			int cost = PlayerCatalog.UpgradeCost(lv);
			var up = UiKit.Btn(row, max ? "MAX LEVEL" : $"UPGRADE {cost:N0}", 34, HudStyle.Green, () => { if (SaveSystem.Upgrade(c)) GameAudio.Coin(); Keep(); }, out _);
			((RectTransform)up.transform).Box(0.60f, 0.05f, 0.97f, 0.25f);
			up.interactable = !max && d.Coins >= cost;
		}

		/// <summary>Rebuild the team list without losing the scroll position.</summary>
		private void Keep()
		{
			var sr = body.GetComponentInChildren<ScrollRect>();
			float y = sr != null ? sr.content.anchoredPosition.y : 0f;
			Rebuild();
			sr = body.GetComponentInChildren<ScrollRect>();
			if (sr != null) sr.content.anchoredPosition = new Vector2(0, y);
		}

		private static void StatBar(Transform row, string name, int value, int level, int i)
		{
			float x = 0.275f + i * 0.235f, v = PlayerCatalog.Stat(value, level);
			UiKit.Label(row, $"{name} {v:0}", 26, Color.white, x, 0.375f, x + 0.22f, 0.49f, TextAlignmentOptions.Left);
			var t = HudStyle.Rect("Track", row).Box(x, 0.31f, x + 0.215f, 0.365f);
			HudStyle.AddImage(t, new Color(0, 0, 0, 0.45f), null, 6f, false);
			HudStyle.AddImage(HudStyle.Rect("Fill", t).Box(0, 0, Mathf.Clamp(v / 110f, 0.08f, 1f), 1), HudStyle.Gold, null, 6f, false);
		}

		private static GameObject batterPrefab;
		private static Texture Portrait(PlayerCard c)
		{
			if (c.IsBatter)
			{
				if (batterPrefab == null) batterPrefab = Resources.Load<GameObject>("Players/Batsman");
				var mine = Resources.Load<GameObject>("Players/" + c.Id);
				return BowlerPortraits.Get(mine != null ? mine : batterPrefab);
			}
			var own = CricketGame.Gameplay.PlayerBody.Load(c.Action);
			if (own != null) return BowlerPortraits.Get(own);
			var s = Gameplay.BowlingSession.Instance;
			if (s == null || s.Controller == null || s.Controller.availableBowlerPrefabs == null) return null;
			foreach (var p in s.Controller.availableBowlerPrefabs) if (p != null && p.name == c.Prefab) return BowlerPortraits.Get(p);
			return null;
		}

		// ------------------------------------------------------------------ settings
		private void Settings()
		{
			Shade();
			var d = SaveSystem.Data;
			var content = UiKit.ScrollList(body, 18, 30);
			Toggle(content, "SOUND", d.Sound, v => d.Sound = v);
			Toggle(content, "VIBRATION", d.Vibrate, v => d.Vibrate = v);
			Toggle(content, "HIGH QUALITY GRAPHICS", d.HighQuality, v => { d.HighQuality = v; MobileSetup.ApplyQuality(); });
			var p = UiKit.Panel(content, UiKit.Card, 0.8f).rectTransform.Fixed(430);
			UiKit.Label(p, "MY RECORD", 48, HudStyle.Gold, 0.05f, 0.84f, 0.95f, 0.97f, TextAlignmentOptions.Left, true);
			string[] k = { "Matches", "Wins", "Runs", "Highest score", "Wickets", "Sixes", "Longest six" };
			string[] v2 = { d.Played.ToString(), d.Won.ToString(), d.Runs.ToString(), d.HighScore.ToString(), d.WicketsTaken.ToString(), d.Sixes.ToString(), $"{d.LongestSix:0} m" };
			for (int i = 0; i < k.Length; i++)
			{
				float y = 0.72f - i * 0.112f;
				UiKit.Label(p, k[i], 36, HudStyle.TextDim, 0.05f, y, 0.6f, y + 0.11f, TextAlignmentOptions.Left);
				UiKit.Label(p, v2[i], 38, Color.white, 0.6f, y, 0.95f, y + 0.11f, TextAlignmentOptions.Right);
			}
		}

		private void Toggle(Transform list, string name, bool on, Action<bool> set)
		{
			var b = UiKit.Btn(list, "", 40, UiKit.CardLight, () => { set(!on); SaveSystem.Save(); Rebuild(); }, out _);
			var r = ((RectTransform)b.transform).Fixed(130);
			UiKit.Label(r, name, 46, Color.white, 0.05f, 0, 0.75f, 1, TextAlignmentOptions.Left, true);
			UiKit.Label(r, on ? "ON" : "OFF", 46, on ? HudStyle.Green : HudStyle.TextDim, 0.75f, 0, 0.95f, 1, TextAlignmentOptions.Right, true);
		}

		private void Update()
		{
			if (wide != UiKit.Wide) { Layout(); if (safe.gameObject.activeSelf) Open(tab); }
			if (!safe.gameObject.activeSelf || !Input.GetKeyDown(KeyCode.Escape)) return; // Android back
			if (modal.gameObject.activeSelf) CloseModal();
			else if (tab != Tab.Home) Open(Tab.Home);
		}
	}

	/// <summary>Phone settings: turns with the phone, screen stays on, and a lighter picture when asked for.</summary>
	public static class MobileSetup
	{
		public static void Apply()
		{
			Screen.autorotateToPortrait = Screen.autorotateToLandscapeLeft = Screen.autorotateToLandscapeRight = true;
			Screen.autorotateToPortraitUpsideDown = false;
			Screen.orientation = ScreenOrientation.AutoRotation;
			Screen.sleepTimeout = SleepTimeout.NeverSleep;
			ApplyQuality();
		}

		public static void ApplyQuality()
		{
			bool high = SaveSystem.Data.HighQuality;
			var rp = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline as UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset;
			// in the Editor this would change the asset on disk
			if (rp == null || Application.isEditor) return;
			rp.renderScale = high ? 0.9f : 0.7f;
			rp.shadowDistance = high ? 45f : 25f;
		}
	}
}
