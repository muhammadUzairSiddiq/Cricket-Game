using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using CricketGame.Audio;
using CricketGame.Gameplay;
using CricketGame.Match;
using CricketGame.Meta;

namespace CricketGame.UI
{
	/// <summary>
	/// Match screen, upright or on its side (<see cref="Layout"/> puts the parts in place). Only the score strip stays on; every other part appears when it is needed and
	/// switches itself off again: bowling controls while aiming, timing bar after a shot, big words after a ball.
	/// </summary>
	public class MatchHud : MonoBehaviour
	{
		private MatchManager match;
		private BowlingSession session;
		private RectTransform safe;

		private GameObject strip, dots, info, bowling, card, picker, pause, result, hint, timing;
		private TextMeshProUGUI score, sub, target, infoText, popBig, popSmall, cardTitle, cardText, bowlerText, sideText, kmh, hintText, timingText, barrierText;
		private CanvasGroup popGroup, timingGroup;
		private readonly Image[] dotImg = new Image[8];
		private readonly TextMeshProUGUI[] dotText = new TextMeshProUGUI[8];
		private readonly List<Button> chips = new List<Button>();
		private readonly List<TextMeshProUGUI> chipText = new List<TextMeshProUGUI>();
		private RectTransform needle, goldZone, timingNeedle, pickerList, finger;
		private Button bowlerButton;
		private float popUntil, popStart, timingUntil;
		private TargetDragger dragger;
		private bool pressOnUi;
		private Texture2D barTex;

		public System.Action<MatchConfig> OnAgain;
		public System.Action OnHome, OnNext;

		private void Start()
		{
			match = MatchManager.Instance;
			session = BowlingSession.Instance;
			dragger = FindAnyObjectByType<TargetDragger>(FindObjectsInactive.Include);
			UiKit.MakeCanvas("Match HUD", transform, 20, out safe);
			BuildStrip(); BuildPopup(); BuildTiming(); BuildBowling(); BuildRelease(); BuildCard(); BuildHint(); BuildRadar(); BuildBatting(); BuildPicker(); BuildPause();
			// things that are only shown must never swallow a swipe or a target drag
			foreach (var part in new[] { strip, dots, info, card, hint, timing, radar, popGroup.gameObject })
				if (part != null) foreach (var g in part.GetComponentsInChildren<Graphic>(true)) if (g.GetComponentInParent<Button>(true) == null) g.raycastTarget = false;
			result = HudStyle.Rect("Result", safe).Stretch().gameObject;
			result.SetActive(false);
			match.PhaseChanged += OnPhase;
			match.ScoreChanged += Refresh;
			match.Popup += ShowPopup;
			match.Timing += ShowTiming;
			Layout();
			OnPhase();
		}

		private bool wide;
		private RectTransform namesBar, pausePanel;

		/// <summary>Puts every part in its place for the way the phone is held. Runs again when it is turned.</summary>
		private void Layout()
		{
			wide = UiKit.Wide;
			// score bug: across the top, or 1040 wide in the top left corner
			void Bar(RectTransform r, float y, float h)
			{
				r.Strip(true, y, h, 20);
				if (wide) r.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(20, -y), new Vector2(1040, h));
			}
			Bar((RectTransform)strip.transform, 18, 96); Bar((RectTransform)dots.transform, 182, 54); Bar(namesBar, 118, 52);
			((RectTransform)replayTag.transform).Box(0.035f, wide ? 0.72f : 0.80f, wide ? 0.16f : 0.30f, wide ? 0.785f : 0.835f);
			((RectTransform)popGroup.transform).Box(wide ? 0.2f : 0.02f, wide ? 0.50f : 0.285f, wide ? 0.8f : 0.98f, wide ? 0.73f : 0.425f);
			((RectTransform)timing.transform).Box(wide ? 0.32f : 0.12f, wide ? 0.03f : 0.055f, wide ? 0.68f : 0.88f, wide ? 0.145f : 0.125f);
			var panel = (RectTransform)bowling.transform;
			if (wide) panel.Place(new Vector2(1, 0), new Vector2(1, 0), new Vector2(-14, 14), new Vector2(900, 500)); else panel.Strip(false, 14, 500, 14);
			release.Box(wide ? 0.3f : 0.08f, wide ? 0.10f : 0.145f, wide ? 0.7f : 0.92f, wide ? 0.21f : 0.215f);
			((RectTransform)card.transform).Box(wide ? 0.2f : 0.05f, 0.05f, wide ? 0.8f : 0.95f, wide ? 0.38f : 0.25f);
			pickerArea.Box(wide ? 0.2f : 0f, wide ? 0.16f : 0.11f, wide ? 0.8f : 1f, wide ? 0.87f : 0.89f);
			pausePanel.Box(wide ? 0.3f : 0.1f, wide ? 0.08f : 0.28f, wide ? 0.7f : 0.9f, wide ? 0.92f : 0.72f);
			((RectTransform)result.transform).Box(wide ? 0.22f : 0f, 0f, wide ? 0.78f : 1f, 1f);
			// batting buttons: one row under one thumb, or in the two bottom corners, clear of the batter
			batting.Box(0f, 0.018f, 1f, wide ? 0.17f : 0.105f);
			void At(Button b, float x0, float x1) => ((RectTransform)b.transform).Box(x0, 0f, x1, 1f);
			if (wide) { At(groundButton, 0.015f, 0.135f); At(loftButton, 0.142f, 0.262f); At(defendButton, 0.76f, 0.88f); At(guideButton, 0.887f, 0.985f); }
			else { At(groundButton, 0.025f, 0.285f); At(loftButton, 0.295f, 0.555f); At(defendButton, 0.585f, 0.80f); At(guideButton, 0.81f, 0.975f); }
			var middle = new Vector2(0.5f, wide ? 0.42f : 0.29f);
			for (int i = 0; i < GuideAngles.Length; i++)
			{
				float a = GuideAngles[i] * Mathf.Deg2Rad;
				var dir = new Vector2(Mathf.Sin(a), Mathf.Cos(a));
				float reach = wide ? 430f : 330f; // the names must stay on a 9:21 screen
				guidePlate[i].rectTransform.Place(middle, new Vector2(0.5f, 0.5f), new Vector2(dir.x * reach, dir.y * 300f), new Vector2(214f, 62f));
				guideArrow[i].Place(middle, new Vector2(0.5f, 0f), new Vector2(dir.x * 150f, dir.y * 130f), new Vector2(8f, 64f));
			}
		}

		private void OnDestroy()
		{
			if (match == null) return;
			match.PhaseChanged -= OnPhase; match.ScoreChanged -= Refresh; match.Popup -= ShowPopup; match.Timing -= ShowTiming;
		}

		// ------------------------------------------------------------------ build
		private void BuildStrip()
		{
			// a television score bug: white score plate, black information plates, square corners
			var root = HudStyle.Rect("Score bug", safe).Strip(true, 18, 96, 20);
			strip = root.gameObject;
			var flag = Plate(root, 0f, 0f, 0.016f, 1f, HudStyle.Gold); flag.name = "Team colour"; teamBar = flag;
			var white = Plate(root, 0.016f, 0f, 0.40f, 1f, new Color(0.95f, 0.955f, 0.96f, 0.97f));
			score = UiKit.Label(white.transform, "", 58, UiKit.Dark, 0.05f, 0f, 0.97f, 1f, TextAlignmentOptions.Left, true);
			var black = Plate(root, 0.40f, 0f, 0.775f, 1f, Ink);
			sub = UiKit.Label(black.transform, "", 28, Color.white, 0.05f, 0f, 0.47f, 1f, TextAlignmentOptions.Left);
			target = UiKit.Label(black.transform, "", 26, HudStyle.Gold, 0.50f, 0f, 0.95f, 1f, TextAlignmentOptions.Right, false, true);
			var v = UiKit.Btn(root, "", 23, Ink, () => match.NextView(), out viewText, false);
			viewButton = v; ((RectTransform)v.transform).Box(0.785f, 0f, 0.895f, 1f);
			var b = UiKit.Btn(root, "II", 40, Ink, () => TogglePause(true), out _);
			((RectTransform)b.transform).Box(0.905f, 0f, 1f, 1f);
			replayTag = Plate(HudStyle.Rect("Replay tag", safe).Box(0f, 0f, 1f, 1f), 0.035f, 0.80f, 0.30f, 0.835f, new Color(0.80f, 0.10f, 0.10f, 0.95f)).gameObject;
			UiKit.Label(replayTag.transform, "REPLAY", 44, Color.white, 0f, 0f, 1f, 1f, TextAlignmentOptions.Center, true);
			foreach (var g in replayTag.transform.parent.GetComponentsInChildren<Graphic>(true)) g.raycastTarget = false;
			replayTag.SetActive(false);

			var row = HudStyle.Rect("This over", safe).Strip(true, 182, 54, 20);
			dots = row.gameObject;
			for (int i = 0; i < dotImg.Length; i++)
			{
				var r = HudStyle.Rect("Ball", row).Place(new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(2 + i * 56, 0), new Vector2(48, 48));
				dotImg[i] = HudStyle.AddImage(r, UiKit.Card, HudStyle.Circle, 1f, false);
				dotText[i] = UiKit.Label(r, "", 28, Color.white, 0.05f, 0, 0.95f, 1);
			}
			barrierText = UiKit.Label(row, "", 36, HudStyle.Gold, 0.45f, 0, 1f, 1f, TextAlignmentOptions.Right, true);

			var ip = Plate(HudStyle.Rect("Names", safe).Strip(true, 118, 52, 20), 0f, 0f, 1f, 1f, Ink);
			info = ip.gameObject; namesBar = (RectTransform)ip.transform.parent;
			infoText = UiKit.Label(ip.transform, "", 30, HudStyle.TextMain, 0.03f, 0, 0.97f, 1);
		}

		private static readonly Color Ink = new Color(0.035f, 0.038f, 0.045f, 0.90f);
		private Image teamBar;
		private TextMeshProUGUI viewText;
		private Button viewButton;
		private GameObject replayTag;

		private static Image Plate(Transform p, float x0, float y0, float x1, float y1, Color c)
		{
			var i = HudStyle.Rect("Plate", p).Box(x0, y0, x1, y1).gameObject.AddComponent<Image>();
			i.color = c; i.raycastTarget = false;
			return i;
		}

		private void BuildPopup()
		{
			var r = HudStyle.Rect("Popup", safe).Box(0.02f, 0.285f, 0.98f, 0.425f);
			popGroup = r.gameObject.AddComponent<CanvasGroup>();
			popGroup.blocksRaycasts = false; popGroup.alpha = 0f;
			popBig = UiKit.Label(r, "", 150, Color.white, 0, 0.3f, 1, 1, TextAlignmentOptions.Center, true);
			popSmall = UiKit.Label(r, "", 46, Color.white, 0, 0, 1, 0.3f);
			foreach (var t in new[] { popBig, popSmall }) { t.outlineWidth = 0.18f; t.outlineColor = new Color32(5, 10, 22, 230); }
		}

		private void BuildTiming()
		{
			var p = UiKit.Panel(safe, new Color(0.03f, 0.055f, 0.11f, 0.86f));
			p.raycastTarget = false;
			p.rectTransform.Box(0.12f, 0.055f, 0.88f, 0.125f);
			timing = p.gameObject;
			timingGroup = timing.AddComponent<CanvasGroup>();
			timingText = UiKit.Label(p.transform, "", 44, Color.white, 0.03f, 0.45f, 0.97f, 1f, TextAlignmentOptions.Center, true);
			Zone(p.transform, 0.05f, 0.95f, HudStyle.Red); Zone(p.transform, 0.186f, 0.814f, new Color(0.95f, 0.6f, 0.2f));
			Zone(p.transform, 0.30f, 0.70f, HudStyle.Green); Zone(p.transform, 0.406f, 0.594f, HudStyle.Gold);
			timingNeedle = Bar(p.transform, Color.white);
			UiKit.Label(p.transform, "EARLY", 20, HudStyle.TextDim, 0.05f, 0f, 0.3f, 0.2f, TextAlignmentOptions.Left);
			UiKit.Label(p.transform, "LATE", 20, HudStyle.TextDim, 0.7f, 0f, 0.95f, 0.2f, TextAlignmentOptions.Right);
			timing.SetActive(false);
		}

		private static RectTransform Zone(Transform p, float a, float b, Color c)
		{
			var r = HudStyle.Rect("Zone", p).Box(a, 0.24f, b, 0.42f);
			var i = r.gameObject.AddComponent<Image>(); i.color = c; i.raycastTarget = false;
			return r;
		}

		private static RectTransform Bar(Transform p, Color c)
		{
			var r = HudStyle.Rect("Needle", p);
			r.anchorMin = new Vector2(0.5f, 0.12f); r.anchorMax = new Vector2(0.5f, 0.54f);
			r.sizeDelta = new Vector2(10, 0);
			HudStyle.AddImage(r, c, null, 4f, false);
			return r;
		}

		private void BuildBowling()
		{
			var p = UiKit.Panel(safe, UiKit.Navy, 0.7f);
			p.rectTransform.Strip(false, 14, 500, 14);
			bowling = p.gameObject;

			bowlerButton = UiKit.Btn(p.transform, "", 34, UiKit.CardLight, OpenPicker, out bowlerText, false);
			((RectTransform)bowlerButton.transform).Box(0.025f, 0.80f, 0.66f, 0.97f);
			var side = UiKit.Btn(p.transform, "", 30, UiKit.CardLight, match.CycleSide, out sideText, false);
			((RectTransform)side.transform).Box(0.68f, 0.80f, 0.975f, 0.97f);

			for (int i = 0; i < 4; i++)
			{
				int k = i;
				var b = UiKit.Btn(p.transform, "", 32, UiKit.Card, () => { session.SelectDeliveryByIndex(k); RefreshBowling(); }, out var t, false);
				chips.Add(b); chipText.Add(t);
			}

			var meter = HudStyle.Rect("Meter", p.transform).Box(0.025f, 0.36f, 0.975f, 0.57f);
			var back = HudStyle.Rect("Bar", meter).Box(0, 0.05f, 1, 0.58f);
			HudStyle.AddImage(back, new Color(0.18f, 0.27f, 0.42f), null, 1.5f, false);
			goldZone = HudStyle.Rect("Perfect", back).Box(0.7f, 0, 0.88f, 1);
			var gi = goldZone.gameObject.AddComponent<Image>(); gi.color = HudStyle.Gold; gi.raycastTarget = false;
			var red = HudStyle.Rect("No-ball", back).Box(MatchManager.NoBallFrom, 0, 1, 1);
			var ri = red.gameObject.AddComponent<Image>(); ri.color = HudStyle.Red; ri.raycastTarget = false;
			needle = HudStyle.Rect("Needle", back);
			needle.anchorMin = new Vector2(0, -0.18f); needle.anchorMax = new Vector2(0, 1.18f); needle.sizeDelta = new Vector2(14, 0);
			HudStyle.AddImage(needle, Color.white, null, 4f, false);
			kmh = UiKit.Label(meter, "", 34, Color.white, 0, 0.6f, 0.5f, 1, TextAlignmentOptions.Left, true);
			UiKit.Label(meter, "PACE: STOP IN THE GOLD", 26, HudStyle.TextDim, 0.5f, 0.6f, 1, 1, TextAlignmentOptions.Right);

			var go = UiKit.Btn(p.transform, "BOWL", 92, HudStyle.Gold, match.TapBowl, out _);
			((RectTransform)go.transform).Box(0.025f, 0.04f, 0.975f, 0.33f);
			bowling.SetActive(false);
		}

		// ---- run-up: two bars close on the gold; tap anywhere as they meet it
		private RectTransform release, barL, barR;
		private const float ReleaseShow = 1.1f;

		private void BuildRelease()
		{
			release = HudStyle.Rect("Release", safe).Box(0.08f, 0.145f, 0.92f, 0.215f);
			var back = HudStyle.Rect("Bar", release).Box(0, 0, 1, 0.55f);
			HudStyle.AddImage(back, new Color(0.05f, 0.09f, 0.17f, 0.85f), null, 1.5f, false);
			float half = 0.055f / ReleaseShow * 0.5f + 0.012f;
			var gold = HudStyle.Rect("Mark", back).Box(0.5f - half, 0, 0.5f + half, 1);
			HudStyle.AddImage(gold, HudStyle.Gold, null, 4f, false);
			barL = HudStyle.Rect("L", back); barR = HudStyle.Rect("R", back);
			foreach (var b in new[] { barL, barR }) { b.sizeDelta = new Vector2(14, 0); HudStyle.AddImage(b, Color.white, null, 4f, false); }
			UiKit.Label(release, "TAP TO RELEASE", 38, Color.white, 0, 0.58f, 1, 1.1f, TextAlignmentOptions.Center, true);
			release.gameObject.SetActive(false);
		}

		private void UpdateRelease()
		{
			float left = match.ReleaseIn;
			bool on = match.Now == MatchManager.Phase.RunUp && !match.PlayerBatting && left >= 0f && left < ReleaseShow && !match.ReleaseTapped;
			if (release.gameObject.activeSelf != on) release.gameObject.SetActive(on);
			if (on)
			{
				float off = Mathf.Clamp01((left - MatchManager.ReleaseMark) / ReleaseShow) * 0.5f;
				barL.anchorMin = new Vector2(0.5f - off, -0.15f); barL.anchorMax = new Vector2(0.5f - off, 1.15f);
				barR.anchorMin = new Vector2(0.5f + off, -0.15f); barR.anchorMax = new Vector2(0.5f + off, 1.15f);
			}
			if (on && !match.Paused && !pressOnUi && (Input.GetMouseButtonDown(0) || Input.GetKeyDown(KeyCode.Space))) match.TapRelease();
		}

		private void BuildCard()
		{
			var p = UiKit.Panel(safe, UiKit.Navy, 0.6f);
			p.raycastTarget = false;
			p.rectTransform.Box(0.05f, 0.05f, 0.95f, 0.25f);
			card = p.gameObject;
			cardTitle = UiKit.Label(p.transform, "", 92, HudStyle.Gold, 0.04f, 0.50f, 0.96f, 0.95f, TextAlignmentOptions.Center, true);
			cardText = UiKit.Label(p.transform, "", 42, Color.white, 0.06f, 0.06f, 0.94f, 0.52f, TextAlignmentOptions.Center, false, true);
			card.SetActive(false);
		}

		// ---- obstacle dial: which directions are open, blocked or worth hitting, including those off screen
		private const int RadarDots = 37;
		private const float RadarHalf = 90f;
		private GameObject radar;
		private readonly Image[] radarDots = new Image[RadarDots];

		private void BuildRadar()
		{
			var r = HudStyle.Rect("Obstacle dial", safe).Box(0, 0, 1, 1);
			radar = r.gameObject;
			for (int i = 0; i < RadarDots; i++)
			{
				float a = Mathf.Lerp(-RadarHalf, RadarHalf, i / (RadarDots - 1f)) * Mathf.Deg2Rad;
				var d = HudStyle.Rect("Dot", r).Place(new Vector2(0.5f, 0.70f), new Vector2(0.5f, 0.5f), new Vector2(Mathf.Sin(a) * 330f, Mathf.Cos(a) * 190f), new Vector2(26f, 26f));
				radarDots[i] = HudStyle.AddImage(d, Color.white, HudStyle.Circle, 1f, false);
			}
			radar.SetActive(false);
		}

		private void UpdateRadar()
		{
			bool on = match.Config != null && match.Config.Kind == MatchKind.Barrier
				&& (match.Now == MatchManager.Phase.Aim || match.Now == MatchManager.Phase.RunUp || match.Now == MatchManager.Phase.Live);
			if (radar.activeSelf != on) radar.SetActive(on);
			if (!on) return;
			for (int i = 0; i < RadarDots; i++)
			{
				int s = match.BarrierAt(Mathf.Lerp(-RadarHalf, RadarHalf, i / (RadarDots - 1f)));
				radarDots[i].color = s > 0 ? HudStyle.Green : s < 0 ? HudStyle.Red : new Color(1f, 1f, 1f, 0.28f);
			}
		}

		// ---- batting: ground or loft, block, and which swipe plays which stroke
		private static readonly float[] GuideAngles = { 0f, 40f, 80f, 125f, -125f, -80f, -40f };
		private RectTransform batting, guide;
		private Button groundButton, loftButton, defendButton, guideButton;
		private readonly TextMeshProUGUI[] guideText = new TextMeshProUGUI[7];
		private readonly Image[] guidePlate = new Image[7];
		private readonly RectTransform[] guideArrow = new RectTransform[7];
		private int guideKey = -1;
		private bool helpOn; // the stroke names show only after HELP is pressed, and go away once the ball is played

		private void BuildBatting()
		{
			guide = HudStyle.Rect("Shot guide", safe).Box(0, 0, 1, 1);
			for (int i = 0; i < GuideAngles.Length; i++)
			{
				var plate = HudStyle.Rect("Stroke", guide);
				guidePlate[i] = HudStyle.AddImage(plate, Ink, null, 2f, false);
				guideText[i] = UiKit.Label(plate, "", 26, Color.white, 0.04f, 0f, 0.96f, 1f, TextAlignmentOptions.Center, false, true);
				// a short stroke with a round end, pointing the way the thumb goes
				var arrow = HudStyle.Rect("Swipe", guide);
				arrow.localRotation = Quaternion.Euler(0f, 0f, -GuideAngles[i]);
				HudStyle.AddImage(arrow, Color.white, null, 4f, false);
				HudStyle.AddImage(HudStyle.Rect("End", arrow).Place(new Vector2(0.5f, 1f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(26f, 26f)), Color.white, HudStyle.Circle, 1f, false);
				guideArrow[i] = arrow;
			}
			foreach (var g in guide.GetComponentsInChildren<Graphic>(true)) g.raycastTarget = false;
			guide.gameObject.SetActive(false);

			batting = HudStyle.Rect("Batting buttons", safe).Box(0f, 0.018f, 1f, 0.105f);
			groundButton = BatButton("GROUND", () => SetLoft(false));
			loftButton = BatButton("LOFT", () => SetLoft(true));
			defendButton = BatButton("DEFEND", () => match.Bat.Defend());
			guideButton = BatButton("HELP", () => { helpOn = !helpOn; PaintBatting(); });
			batting.gameObject.SetActive(false);
			match.Bat.OnButton = OnBatButton;
			PaintBatting();
		}

		private Camera UiCamera { get { var c = batting.GetComponentInParent<Canvas>().rootCanvas; return c.renderMode == RenderMode.ScreenSpaceOverlay ? null : c.worldCamera; } }

		private Button BatButton(string text, System.Action click) => UiKit.Btn(batting, text, 42, UiKit.CardLight, click, out _);

		private bool OnBatButton(Vector2 p)
		{
			if (!batting.gameObject.activeInHierarchy) return false;
			var c = UiCamera;
			foreach (var b in new[] { groundButton, loftButton, defendButton, guideButton }) if (RectTransformUtility.RectangleContainsScreenPoint((RectTransform)b.transform, p, c)) return true;
			return false;
		}

		private void SetLoft(bool on) { match.Bat.Lofted = on; PaintBatting(); }

		private void PaintBatting()
		{
			void Paint(Button b, bool on)
			{
				b.GetComponent<Image>().color = on ? HudStyle.Gold : UiKit.CardLight;
				b.GetComponentInChildren<TextMeshProUGUI>(true).color = on ? UiKit.Dark : Color.white;
			}
			Paint(groundButton, !match.Bat.Lofted); Paint(loftButton, match.Bat.Lofted); Paint(defendButton, false); Paint(guideButton, helpOn);
			guideKey = -1;
		}

		private void UpdateBatting()
		{
			var ph = match.Now;
			bool on = match.Config != null && match.PlayerBatting && !match.Replaying && !timing.activeSelf
				&& (ph == MatchManager.Phase.Aim || ph == MatchManager.Phase.RunUp || ph == MatchManager.Phase.Live);
			if (batting.gameObject.activeSelf != on) batting.gameObject.SetActive(on);
			bool names = on && helpOn;
			if (guide.gameObject.activeSelf != names) guide.gameObject.SetActive(names);
			if (on && !match.Paused)
			{
				if (Input.GetKeyDown(KeyCode.L)) SetLoft(!match.Bat.Lofted);
				if (Input.GetKeyDown(KeyCode.D)) match.Bat.Defend();
			}
			if (!names) return;
			// once the swipe is made only that stroke stays lit
			int pick = -1;
			if (match.Bat.Fired && !match.Bat.Tap)
			{
				float best = 999f;
				for (int i = 0; i < GuideAngles.Length; i++) { float d = Mathf.Abs(Mathf.DeltaAngle(GuideAngles[i], match.Bat.ScreenAngle)); if (d < best) { best = d; pick = i; } }
			}
			int key = (match.Bat.Lofted ? 1 : 0) + (match.Striker != null && match.Striker.LeftHanded ? 2 : 0) + (pick + 1) * 4 + (int)ph * 64 + match.ViewName.GetHashCode() * 1024;
			if (key == guideKey) return;
			guideKey = key;
			for (int i = 0; i < GuideAngles.Length; i++)
			{
				bool lit = pick == i, faint = match.Bat.Fired && !lit;
				guideText[i].text = match.StrokeFor(GuideAngles[i]);
				guidePlate[i].color = lit ? HudStyle.Gold : new Color(Ink.r, Ink.g, Ink.b, faint ? 0.15f : 0.62f);
				guideText[i].color = lit ? UiKit.Dark : new Color(1f, 1f, 1f, faint ? 0.25f : 1f);
				foreach (var g in guideArrow[i].GetComponentsInChildren<Image>(true)) g.color = lit ? HudStyle.Gold : new Color(1f, 1f, 1f, faint ? 0.12f : 0.5f);
			}
		}

		private void BuildHint()
		{
			var r = HudStyle.Rect("Hint", safe).Box(0, 0, 1, 1);
			hint = r.gameObject;
			var bar = UiKit.Panel(r, new Color(0.03f, 0.055f, 0.11f, 0.8f)); bar.raycastTarget = false;
			bar.rectTransform.Box(0.06f, 0.135f, 0.94f, 0.185f);
			hintText = UiKit.Label(bar.transform, "", 40, Color.white, 0.03f, 0, 0.97f, 1);
			finger = HudStyle.Rect("Finger", r).Place(new Vector2(0.5f, 0.25f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(110, 110));
			HudStyle.AddImage(finger, new Color(1, 1, 1, 0.65f), HudStyle.Circle, 1f, false);
			hint.SetActive(false);
		}

		private void BuildPicker()
		{
			var bg = HudStyle.Rect("Bowler picker", safe).Stretch();
			HudStyle.AddImage(bg, new Color(0, 0.01f, 0.03f, 0.9f), null, 0.3f);
			picker = bg.gameObject;
			UiKit.Label(bg, "CHOOSE BOWLER", 76, HudStyle.Gold, 0.05f, 0.90f, 0.95f, 0.97f, TextAlignmentOptions.Center, true);
			var area = pickerArea = HudStyle.Rect("Area", bg).Box(0, 0.11f, 1, 0.89f);
			pickerList = UiKit.ScrollList(area, 16, 20);
			var close = UiKit.Btn(bg, "BACK", 52, UiKit.CardLight, () => picker.SetActive(false), out _);
			((RectTransform)close.transform).Box(0.2f, 0.025f, 0.8f, 0.09f);
			picker.SetActive(false);
		}

		private RectTransform pickerArea;
		private Button simButton;
		private TextMeshProUGUI soundLabel;
		private void BuildPause()
		{
			var bg = HudStyle.Rect("Pause", safe).Stretch();
			HudStyle.AddImage(bg, HudStyle.Backdrop, null, 0.3f);
			pause = bg.gameObject;
			var p = UiKit.Panel(bg, UiKit.Card, 0.6f).rectTransform.Box(0.1f, 0.28f, 0.9f, 0.72f);
			pausePanel = p;
			UiKit.Label(p, "PAUSED", 88, Color.white, 0.05f, 0.82f, 0.95f, 0.97f, TextAlignmentOptions.Center, true);
			((RectTransform)UiKit.Btn(p, "RESUME", 60, HudStyle.Gold, () => TogglePause(false), out _).transform).Box(0.08f, 0.62f, 0.92f, 0.79f);
			simButton = UiKit.Btn(p, "SIMULATE OVER", 48, UiKit.CardLight, () => { TogglePause(false); match.SimulateOver(); }, out _);
			((RectTransform)simButton.transform).Box(0.08f, 0.43f, 0.92f, 0.59f);
			((RectTransform)UiKit.Btn(p, "", 48, UiKit.CardLight, () => { SaveSystem.Data.Sound = !SaveSystem.Data.Sound; SaveSystem.Save(); soundLabel.text = SaveSystem.Data.Sound ? "SOUND ON" : "SOUND OFF"; }, out soundLabel).transform).Box(0.08f, 0.24f, 0.92f, 0.40f);
			((RectTransform)UiKit.Btn(p, "LEAVE MATCH", 48, HudStyle.Red, () => { pause.SetActive(false); match.QuitToMenu(); OnHome?.Invoke(); }, out _).transform).Box(0.08f, 0.05f, 0.92f, 0.21f);
			pause.SetActive(false);
		}

		// ------------------------------------------------------------------ behaviour
		private void TogglePause(bool on)
		{
			match.SetPaused(on);
			pause.SetActive(match.Paused);
			if (!match.Paused) return;
			soundLabel.text = SaveSystem.Data.Sound ? "SOUND ON" : "SOUND OFF";
			simButton.gameObject.SetActive(match.Config.Kind == MatchKind.FullMatch && match.Config.Overs >= 5);
		}

		private void OnPhase()
		{
			var ph = match.Now;
			bool playing = ph != MatchManager.Phase.Menu && ph != MatchManager.Phase.Result;
			bool aim = ph == MatchManager.Phase.Aim;
			strip.SetActive(playing && ph != MatchManager.Phase.Intro);
			dots.SetActive(playing && ph != MatchManager.Phase.Intro && ph != MatchManager.Phase.Break);
			info.SetActive(aim || ph == MatchManager.Phase.RunUp);
			bowling.SetActive(aim && !match.PlayerBatting);
			card.SetActive(ph == MatchManager.Phase.Intro || ph == MatchManager.Phase.Break);
			result.SetActive(ph == MatchManager.Phase.Result);
			if (helpOn && (ph == MatchManager.Phase.Dead || !playing)) { helpOn = false; PaintBatting(); }
			picker.SetActive(false);
			if (match.Paused) pause.SetActive(true); else pause.SetActive(false);
			if (ph == MatchManager.Phase.Menu || ph == MatchManager.Phase.Result) { popUntil = 0f; popGroup.alpha = 0f; timing.SetActive(false); } if (ph == MatchManager.Phase.RunUp) timing.SetActive(false); // the batting buttons need its place

			var c = match.Config;
			bool teachBat = c != null && match.PlayerBatting && (SaveSystem.Data.Played < 2 || c.Kind == MatchKind.NetsBat) && (aim || ph == MatchManager.Phase.RunUp || ph == MatchManager.Phase.Live);
			bool teachBowl = c != null && !match.PlayerBatting && SaveSystem.Data.WicketsTaken == 0 && match.Innings != null && match.Innings.Balls < 2 && aim;
			hint.SetActive(playing && (teachBat || teachBowl));
			if (teachBat) hintText.text = ph == MatchManager.Phase.Live ? "SWIPE AS THE BALL REACHES YOU" : "SWIPE WHERE YOU WANT TO HIT. LOFT = IN THE AIR";
			if (teachBowl) hintText.text = "DRAG THE TARGET, THEN STOP THE NEEDLE IN GOLD";
			var hb = (RectTransform)hintText.transform.parent;
			if (wide) hb.Box(0.27f, 0.185f, 0.73f, 0.25f);
			else if (teachBowl) hb.Box(0.06f, 0.32f, 0.94f, 0.37f); else hb.Box(0.06f, 0.115f, 0.94f, 0.165f);
			finger.gameObject.SetActive(teachBat && ph != MatchManager.Phase.Live);

			if (ph == MatchManager.Phase.Intro) FillIntro();
			if (ph == MatchManager.Phase.Break) FillBreak();
			if (ph == MatchManager.Phase.Result) BuildResult();
			if (playing) Refresh();
		}

		private void FillIntro()
		{
			var c = match.Config;
			cardTitle.text = c.Title;
			string story = string.IsNullOrEmpty(c.Story) ? LevelCatalog.Describe(c) : c.Story + "\n" + (c.Story == LevelCatalog.Describe(c) ? "" : LevelCatalog.Describe(c));
			cardText.text = c.Kind == MatchKind.FullMatch ? $"{Teams.Mine.Name} v {match.Opponent.Name}\n{story}\n{(match.PlayerBatting ? "You bat first" : "You bowl first")}" : story;
		}

		private void FillBreak()
		{
			cardTitle.text = $"TARGET {match.Innings.Target}";
			cardText.text = match.PlayerBatting ? $"You need {match.Innings.Target} from {match.Innings.MaxBalls} balls" : $"Defend {match.Innings.Target - 1} in {match.Innings.MaxBalls} balls";
		}

		private void Refresh()
		{
			var i = match.Innings; var c = match.Config;
			if (i == null || c == null || match.Now == MatchManager.Phase.Menu) return;
			string team = i.PlayerBatting ? Teams.Mine.Short : match.Opponent.Short;
			bool tasks = c.Kind == MatchKind.Barrier || c.Kind == MatchKind.StumpHunt || c.Kind == MatchKind.NetsBowl;
			barrierText.text = match.BarrierHint;
			teamBar.color = i.PlayerBatting ? new Color(0.10f, 0.55f, 0.28f) : match.Opponent.Kit;
			viewText.text = $"VIEW\n<size=78%>{match.ViewName}</size>"; viewButton.interactable = !tasks || !i.PlayerBatting;
			if (tasks)
			{
				bool free = c.Kind == MatchKind.NetsBowl;
				score.text = c.Kind == MatchKind.Barrier ? $"{match.CleanHits} CLEAN" : $"{match.CleanHits} HIT" + (match.CleanHits == 1 ? "" : "S");
				sub.text = free ? c.Title : $"GOAL {c.Goal}";
				target.text = free ? "" : $"{i.BallsLeft} BALLS\nLEFT";
			}
			else if (c.Kind == MatchKind.OneBall) { score.text = "ONE BALL"; sub.text = "LONGEST HIT WINS"; target.text = $"BEST {SaveSystem.Data.OneBallBest:0} m"; }
			else
			{
				score.text = $"{team} {i.Runs}/{i.Wickets}";
				sub.text = $"OV {i.Overs}" + (c.Kind == MatchKind.FullMatch ? $" / {c.Overs}" : "");
				if (i.Target > 0) target.text = i.PlayerBatting ? $"NEED {i.Needed}\nFROM {i.BallsLeft}" : $"THEY NEED {i.Needed}\nFROM {i.BallsLeft}";
				else target.text = c.Kind == MatchKind.Endless ? $"BEST {SaveSystem.Data.EndlessBest}" : c.Kind == MatchKind.NetsBat ? "NETS" : $"{i.BallsLeft} BALLS\nLEFT";
			}
			var s = match.Striker;
			string free2 = match.FreeHit ? "FREE HIT!    " : "";
			infoText.text = tasks ? $"{match.BowlerName}" : s != null ? $"{free2}{s.Name}  {s.Runs} ({s.Balls})     v     {match.BowlerName}" : "";
			info.GetComponent<Image>().color = match.FreeHit ? new Color(0.1f, 0.5f, 0.25f, 0.9f) : Ink;

			int n = i.ThisOver.Count, from = Mathf.Max(0, n - dotImg.Length), shown = Mathf.Clamp(n - from, 6, dotImg.Length);
			for (int k = 0; k < dotImg.Length; k++)
			{
				dotImg[k].gameObject.SetActive(k < shown);
				string m = from + k < n ? i.ThisOver[from + k] : "";
				dotText[k].text = m == "0" ? "\u2022" : m == "OK" ? "+" : m;
				dotImg[k].color = m == "W" ? (i.PlayerBatting ? HudStyle.Red : HudStyle.Gold) : m == "6" || m == "OK" ? HudStyle.Gold : m == "4" ? HudStyle.Green : m == "" ? new Color(0.09f, 0.13f, 0.22f, 0.55f) : UiKit.CardLight;
				dotText[k].color = m == "6" || m == "4" || m == "OK" || (m == "W" && !i.PlayerBatting) ? UiKit.Dark : Color.white;
			}
			RefreshBowling();
		}

		private void RefreshBowling()
		{
			if (!bowling.activeSelf) return;
			var b = match.Bowler;
			bool can = match.CanChooseBowler;
			bowlerText.text = b == null ? "" : $"{b.Name}\n<size=70%><color=#A3B3CC>{b.Style}{(can ? "   TAP TO CHANGE" : "")}</color></size>";
			bowlerButton.interactable = can;
			sideText.text = session.IsOverTheWicket(session.IsOnSpawn01) ? "OVER\nTHE WICKET" : "AROUND\nTHE WICKET";
			var opts = session.GetDeliveryOptions();
			for (int i = 0; i < chips.Count; i++)
			{
				bool on = i < opts.Count;
				chips[i].gameObject.SetActive(on);
				if (!on) continue;
				((RectTransform)chips[i].transform).Box(0.025f + 0.95f * i / opts.Count, 0.60f, 0.025f + 0.95f * (i + 1) / opts.Count, 0.77f, i == 0 ? 2 : 4);
				bool sel = opts[i] == session.CurrentDelivery;
				chipText[i].text = BowlingSession.DeliveryName(opts[i]);
				chips[i].GetComponent<Image>().color = sel ? HudStyle.Gold : UiKit.CardLight;
				chipText[i].color = sel ? UiKit.Dark : Color.white;
			}
			goldZone.Box(match.PerfectFrom, 0, match.PerfectTo, 1);
		}

		private void OpenPicker()
		{
			if (!match.CanChooseBowler) return;
			UiKit.Clear(pickerList);
			foreach (var c in SaveSystem.OwnedCards(false))
			{
				var card2 = c;
				bool ok = match.BowlerAllowed(c);
				var row = UiKit.Btn(pickerList, "", 40, ok ? UiKit.CardLight : UiKit.Card, () => { if (!match.BowlerAllowed(card2)) return; picker.SetActive(false); match.ChooseBowler(card2); }, out var t, false);
				((RectTransform)row.transform).Fixed(150);
				row.interactable = ok;
				t.alignment = TextAlignmentOptions.Left;
				t.rectTransform.Stretch(40, 40, 8, 8);
				t.text = $"{c.Name}   <color=#FFCA33>LV {SaveSystem.CardLevel(c.Id)}</color>\n<size=72%><color=#A3B3CC>{c.Style}.  {(ok ? c.PowerText : "No overs left or just bowled")}</color></size>";
			}
			picker.SetActive(true);
		}

		private float popGrow = 0.45f;

		private void ShowPopup(string big, string small, Color c)
		{
			popBig.text = big; popSmall.text = small; popBig.color = c;
			popGrow = Mathf.Clamp(popBig.rectTransform.rect.width / Mathf.Max(1f, popBig.preferredWidth) - 1f, 0f, 0.45f); // a long word must not start wider than the screen
			popStart = Time.unscaledTime; popUntil = popStart + (big.EndsWith("!") ? 1.7f : 1.15f);
		}

		private void ShowTiming(Grade g, float ms)
		{
			timing.SetActive(true);
			timingUntil = Time.unscaledTime + 1.5f;
			string side = ms < 0 ? "EARLY" : "LATE";
			timingText.text = g == Grade.Perfect ? "PERFECT!" : g == Grade.Good ? "GOOD" : g == Grade.Ok ? $"OK, A BIT {side}" : g == Grade.Miss ? $"MISSED, TOO {side}" : side;
			timingText.color = g == Grade.Perfect ? HudStyle.Gold : g == Grade.Good ? HudStyle.Green : g == Grade.Ok ? new Color(0.98f, 0.68f, 0.3f) : HudStyle.Red;
			float x = 0.5f + Mathf.Clamp(ms / 215f, -1f, 1f) * 0.45f;
			timingNeedle.anchorMin = new Vector2(x, 0.12f); timingNeedle.anchorMax = new Vector2(x, 0.54f);
		}

		private void Update()
		{
			if (match == null) return;
			float now = Time.unscaledTime;
			if (wide != UiKit.Wide) { Layout(); OnPhase(); }
			UpdateRadar(); UpdateBatting();
			if (replayTag.activeSelf != match.Replaying) replayTag.SetActive(match.Replaying);
			if (match.Replaying) replayTag.GetComponent<Image>().color = new Color(0.80f, 0.10f, 0.10f, 0.7f + 0.3f * Mathf.Abs(Mathf.Sin(now * 2.4f)));

			float left = popUntil - now;
			popGroup.alpha = left <= 0f ? 0f : Mathf.Clamp01(left / 0.3f);
			if (left > 0f) popGroup.transform.localScale = Vector3.one * (1f + popGrow * Mathf.Exp(-(now - popStart) * 11f));

			if (timing.activeSelf)
			{
				float tl = timingUntil - now;
				timingGroup.alpha = Mathf.Clamp01(tl / 0.3f);
				if (tl <= 0f) timing.SetActive(false);
			}

			if (finger.gameObject.activeInHierarchy)
			{
				float k = Mathf.Repeat(now, 1.6f) / 0.7f;
				finger.anchoredPosition = Vector2.Lerp(Vector2.zero, new Vector2(170, 330), Mathf.SmoothStep(0, 1, k));
				finger.GetComponent<Image>().color = new Color(1, 1, 1, k < 1f ? 0.65f : Mathf.Max(0f, 0.65f - (k - 1f) * 1.6f));
			}

			// a press that began on a button never moves the target
			if (Input.GetMouseButtonDown(0)) pressOnUi = UiKit.PointerOverUi();
			UpdateRelease();
			bool aimBowl = match.Now == MatchManager.Phase.Aim && !match.PlayerBatting;
			if (dragger != null && session.State == "PitchCam")
			{
				if (dragger.enabled) dragger.enabled = false; // aiming works from anywhere on the pitch, not only on the ring
				if (aimBowl && !match.Paused && !picker.activeSelf && Input.GetMouseButton(0) && !pressOnUi) match.AimAt(Input.mousePosition);
			}

			if (bowling.activeSelf)
			{
				var s = session.Controller != null ? session.Controller.SpeedControllerRef : null;
				if (s != null)
				{
					needle.anchorMin = new Vector2(s.MeterValue, -0.18f); needle.anchorMax = new Vector2(s.MeterValue, 1.18f);
					kmh.text = $"{s.GetPreciseSpeed() * BowlingSession.KmhPerSpeedUnit:0} KM/H";
				}
				if (Input.GetKeyDown(KeyCode.Space) && !match.Paused && !picker.activeSelf) match.TapBowl();
			}
			if (Input.GetKeyDown(KeyCode.Escape)) // Android back
			{
				if (picker.activeSelf) picker.SetActive(false);
				else if (strip.activeSelf) TogglePause(!match.Paused);
			}
		}

		// ------------------------------------------------------------------ result
		private void BuildResult()
		{
			UiKit.Clear(result.transform);
			var r = match.Result; var c = match.Config;
			if (r == null) return;
			var bg = HudStyle.Rect("Shade", result.transform).Stretch(-1600, -1600, -400, -400);
			HudStyle.AddImage(bg, new Color(0.01f, 0.03f, 0.07f, 0.72f), null, 0.3f);
			var p = (RectTransform)result.transform;
			UiKit.Label(p, c.Title, 44, HudStyle.TextDim, 0.05f, 0.90f, 0.95f, 0.94f);
			UiKit.Label(p, r.Headline, 150, r.Won ? HudStyle.Gold : Color.white, 0.04f, 0.79f, 0.96f, 0.90f, TextAlignmentOptions.Center, true);
			UiKit.Label(p, r.Detail, 46, Color.white, 0.05f, 0.745f, 0.95f, 0.785f);
			if (r.ShowStars) UiKit.Stars(p, r.Stars, 0.22f, 0.63f, 0.78f, 0.735f);

			var panel = UiKit.Panel(p, UiKit.Card, 0.7f).rectTransform.Box(0.06f, 0.42f, 0.94f, 0.61f);
			UiKit.Label(panel, $"+{r.Coins}", 88, HudStyle.Gold, 0.02f, 0.52f, 0.5f, 0.95f, TextAlignmentOptions.Center, true);
			UiKit.Label(panel, "COINS", 30, HudStyle.TextDim, 0.02f, 0.36f, 0.5f, 0.52f);
			UiKit.Label(panel, $"+{r.Xp}", 88, new Color(0.45f, 0.8f, 1f), 0.5f, 0.52f, 0.98f, 0.95f, TextAlignmentOptions.Center, true);
			UiKit.Label(panel, "XP", 30, HudStyle.TextDim, 0.5f, 0.36f, 0.98f, 0.52f);
			SaveSystem.LevelProgress(out int lv, out int into, out int need);
			var track = HudStyle.Rect("XP", panel).Box(0.05f, 0.09f, 0.95f, 0.21f);
			HudStyle.AddImage(track, UiKit.CardLight, null, 3f, false);
			HudStyle.AddImage(HudStyle.Rect("Fill", track).Box(0, 0, Mathf.Max(0.04f, into / (float)need), 1), new Color(0.35f, 0.75f, 1f), null, 3f, false);
			UiKit.Label(panel, r.LevelAfter > r.LevelBefore ? $"LEVEL UP!  LEVEL {lv}" : $"LEVEL {lv}", 30, r.LevelAfter > r.LevelBefore ? HudStyle.Gold : HudStyle.TextDim, 0.05f, 0.215f, 0.95f, 0.36f);

			if (r.Unlocked.Count > 0)
			{
				var u = UiKit.Panel(p, new Color(0.10f, 0.32f, 0.20f, 0.97f), 0.7f).rectTransform.Box(0.06f, 0.31f, 0.94f, 0.405f);
				string names = "";
				foreach (var k in r.Unlocked) names += (names == "" ? "" : ",  ") + k.Name;
				UiKit.Label(u, "NEW PLAYER UNLOCKED", 30, HudStyle.Gold, 0.04f, 0.6f, 0.96f, 0.95f);
				UiKit.Label(u, names, 48, Color.white, 0.04f, 0.08f, 0.96f, 0.62f, TextAlignmentOptions.Center, true);
			}
			bool next = OnNext != null && r.Won && (c.CareerLevel >= 0 && c.CareerLevel + 1 < LevelCatalog.CareerLevels || c.Tournament && SaveSystem.Data.TourRound > 0);
			bool again = !c.Tournament && c.Kind != MatchKind.OneBall;
			float y = 0.18f;
			if (next || again)
			{
				var main = UiKit.Btn(p, next ? (c.Tournament ? "NEXT ROUND" : "NEXT LEVEL") : r.Won ? "PLAY AGAIN" : "TRY AGAIN", 72, HudStyle.Gold, () => { if (next) OnNext(); else OnAgain?.Invoke(match.Config); }, out _);
				((RectTransform)main.transform).Box(0.06f, y, 0.94f, y + 0.095f);
			}
			((RectTransform)UiKit.Btn(p, "HOME", 54, UiKit.CardLight, () => { match.QuitToMenu(); OnHome?.Invoke(); }, out _).transform).Box(0.06f, 0.085f, 0.94f, 0.165f);
		}
	}
}
