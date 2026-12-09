using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using CricketGame.Gameplay;

namespace CricketGame.UI
{
	/// <summary>
	/// Complete in-game HUD for the bowling prototype, built entirely from code:
	/// scoreboard, bowler card, camera selector, bowling-side + delivery dock, BOWL button,
	/// last-ball card, bowler selection menu, pause menu, controls overlay and toasts.
	/// </summary>
	public class BowlingHUD : MonoBehaviour
	{
		private static BowlingHUD instance;
		private static readonly List<RaycastResult> raycastHits = new List<RaycastResult>();

		private BowlingSession session;
		private Canvas canvas;
		private GraphicRaycaster raycaster;
		private CanvasGroup mainGroup;
		private CanvasScaler scaler;

		// Bowler card
		private Image cardAccent, badgeBg, cardPortraitFrame;
		private RawImage cardPortrait;
		private TextMeshProUGUI bowlerName, bowlerStyle, badgeText;
		private Button changeBowlerBtn;

		// Scoreboard
		private TextMeshProUGUI oversValue, wicketsValue, avgValue, topValue;
		private readonly Image[] overDots = new Image[BowlingSession.BallsPerOver];
		private readonly TextMeshProUGUI[] overDotLabels = new TextMeshProUGUI[BowlingSession.BallsPerOver];

		// Phase banner
		private TextMeshProUGUI bannerTitle, bannerSub, timerText;
		private RectTransform timerPill;
		private Image timerFill;

		// Camera selector
		private readonly List<(CameraView view, Image bg, TextMeshProUGUI label)> cameraButtons = new List<(CameraView, Image, TextMeshProUGUI)>();

		// Dock
		private Button sideOverBtn, sideAroundBtn;
		private Image sideOverBg, sideAroundBg;
		private TextMeshProUGUI sideOverLabel, sideAroundLabel;
		private RectTransform deliveryRow;
		private readonly List<(DeliveryType type, Button btn, Image bg, TextMeshProUGUI label)> deliveryButtons = new List<(DeliveryType, Button, Image, TextMeshProUGUI)>();
		private Button bowlBtn;
		private Image bowlBg;
		private TextMeshProUGUI bowlLabel, bowlSub;
		private PaceMeterUI paceMeter;

		// Last ball
		private CanvasGroup lastCard;
		private TextMeshProUGUI lastHeader, lastSpeed, lastLength, lastDelivery, lastResult;
		private Image lastResultBg;

		// Toast
		private RectTransform toastRoot;
		private CanvasGroup toastGroup;
		private Image toastBg;
		private TextMeshProUGUI toastTitle, toastSub;
		private Coroutine toastRoutine;

		// Modals
		private GameObject bowlerModal, helpModal, pauseModal;
		private readonly List<(int index, Image bg, Image outline, TextMeshProUGUI tag)> bowlerCards = new List<(int, Image, Image, TextMeshProUGUI)>();

		// Change detection
		private GameObject lastBowler;
		private bool lastSpawn01;
		private DeliveryType lastDeliveryType;
		private string lastState = "";
		private CameraView lastView = (CameraView)(-1);
		private bool paused;
		private ConditionsPanelUI conditionsPanel;

		public static bool IsScreenPointOverHud(Vector2 screenPoint)
		{
			if (instance == null || instance.raycaster == null || EventSystem.current == null) return false;
			var ped = new PointerEventData(EventSystem.current) { position = screenPoint };
			raycastHits.Clear();
			instance.raycaster.Raycast(ped, raycastHits);
			return raycastHits.Count > 0;
		}

		private void Awake()
		{
			instance = this;
		}

		private void Start()
		{
			session = BowlingSession.Instance;
			EnsureEventSystem();
			BuildCanvas();
			BuildBowlerCard();
			BuildScoreboard();
			BuildBanner();
			BuildCameraPanel();
			conditionsPanel = new ConditionsPanelUI(Main, new Vector2(-28, -206));
			BuildDock();
			paceMeter = new PaceMeterUI(Main);
			BuildLastBallCard();
			BuildToast();
			BuildBowlerModal();
			BuildHelpModal();
			BuildPauseModal();

			if (session != null)
			{
				session.SetupChanged += RefreshSetup;
				session.DeliveryCompleted += OnDeliveryCompleted;
				session.OverCompleted += OnOverCompleted;
				session.WicketHit += OnWicketHit;
			}
			if (CameraViewManager.Instance != null)
			{
				CameraViewManager.Instance.ViewChanged += OnViewChanged;
			}
			RefreshStats();
		}

		private void OnDestroy()
		{
			if (instance == this) instance = null;
			conditionsPanel?.Dispose();
			if (session != null)
			{
				session.SetupChanged -= RefreshSetup;
				session.DeliveryCompleted -= OnDeliveryCompleted;
				session.OverCompleted -= OnOverCompleted;
				session.WicketHit -= OnWicketHit;
			}
			if (CameraViewManager.Instance != null)
			{
				CameraViewManager.Instance.ViewChanged -= OnViewChanged;
			}
			if (paused)
			{
				Time.timeScale = 1f;
				AudioListener.pause = false;
			}
			if (canvas != null) Destroy(canvas.gameObject);
		}

		// =====================================================================
		// Build
		// =====================================================================

		private static void EnsureEventSystem()
		{
			if (EventSystem.current != null || FindFirstObjectByType<EventSystem>() != null) return;
			var es = new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
			DontDestroyOnLoad(es);
		}

		private void BuildCanvas()
		{
			var go = new GameObject("Bowling HUD Canvas", typeof(RectTransform));
			go.layer = 5;
			canvas = go.AddComponent<Canvas>();
			canvas.renderMode = RenderMode.ScreenSpaceOverlay;
			canvas.sortingOrder = 20;
			scaler = go.AddComponent<CanvasScaler>();
			scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
			scaler.referenceResolution = new Vector2(1920f, 1080f);
			scaler.matchWidthOrHeight = 0.5f;
			raycaster = go.AddComponent<GraphicRaycaster>();

			var main = HudStyle.Rect("HUD", go.transform).Stretch();
			mainGroup = main.gameObject.AddComponent<CanvasGroup>();
			mainGroup.alpha = 0f;
		}

		private Transform Main => mainGroup.transform;

		private void BuildBowlerCard()
		{
			var card = HudStyle.Panel("Bowler Card", Main, HudStyle.PanelBg).rectTransform;
			card.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(28, -28), new Vector2(470, 176));

			cardAccent = HudStyle.Panel("Accent", card, BowlingSideMarkers.PaceColor, 3f);
			cardAccent.raycastTarget = false;
			cardAccent.rectTransform.Place(new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(10, 0), new Vector2(8, 150));

			cardPortrait = PortraitFrame(card, BowlingSideMarkers.PaceColor, new Vector2(28, -14), 98f, out cardPortraitFrame);

			var caption = HudStyle.Text(card, "Caption", "BOWLER IN ATTACK", 17, HudStyle.TextDim);
			caption.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(140, -14), new Vector2(220, 24));
			caption.characterSpacing = 4f;

			bowlerName = HudStyle.Text(card, "Name", "-", 36, HudStyle.TextMain, TextAlignmentOptions.Left, true);
			bowlerName.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(138, -44), new Vector2(316, 44));
			bowlerName.enableAutoSizing = true;
			bowlerName.fontSizeMin = 22f;
			bowlerName.fontSizeMax = 36f;
			bowlerName.overflowMode = TextOverflowModes.Ellipsis;

			bowlerStyle = HudStyle.Text(card, "Style", "", 16, HudStyle.TextDim);
			bowlerStyle.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(140, -88), new Vector2(316, 24));
			bowlerStyle.enableAutoSizing = true;
			bowlerStyle.fontSizeMin = 12f;
			bowlerStyle.fontSizeMax = 16f;

			badgeBg = HudStyle.Panel("Badge", card, BowlingSideMarkers.PaceColor, 2.5f);
			badgeBg.raycastTarget = false;
			badgeBg.rectTransform.Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-16, -14), new Vector2(84, 30));
			badgeText = HudStyle.Text(badgeBg.transform, "Text", "PACE", 18, Color.black, TextAlignmentOptions.Center, true);

			changeBowlerBtn = HudStyle.MakeButton(card, "Change Bowler", "CHANGE BOWLER  <color=#FFC933>[B]</color>", 19, HudStyle.ButtonBg, out _, out _);
			((RectTransform)changeBowlerBtn.transform).Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(8, 14), new Vector2(420, 42));
			changeBowlerBtn.onClick.AddListener(() => { ClearSelection(); ToggleBowlerModal(true); });
		}

		private void BuildScoreboard()
		{
			var board = HudStyle.Panel("Scoreboard", Main, HudStyle.PanelBg).rectTransform;
			board.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -28), new Vector2(820, 86));

			var row = HudStyle.Rect("Row", board).Stretch(16, 16, 8, 8);
			var h = HudStyle.Row(row, 10);
			h.childForceExpandWidth = false;

			oversValue = StatBlock(row, "OVERS", "0.0", 110);

			// This-over dots
			var dotsBlock = HudStyle.Rect("This Over", row);
			dotsBlock.gameObject.AddComponent<LayoutElement>().preferredWidth = 250;
			var cap = HudStyle.Text(dotsBlock, "Caption", "THIS OVER", 14, HudStyle.TextDim, TextAlignmentOptions.Center);
			cap.rectTransform.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -2), new Vector2(240, 20));
			cap.characterSpacing = 3f;
			var dots = HudStyle.Rect("Dots", dotsBlock);
			dots.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 4), new Vector2(234, 34));
			var dh = HudStyle.Row(dots, 6);
			for (int i = 0; i < overDots.Length; i++)
			{
				var d = HudStyle.Rect("Dot" + i, dots);
				overDots[i] = HudStyle.AddImage(d, HudStyle.PanelLight, HudStyle.Circle, 1f, false);
				overDots[i].preserveAspect = true;
				overDotLabels[i] = HudStyle.Text(d, "L", "", 18, Color.white, TextAlignmentOptions.Center, true);
			}

			wicketsValue = StatBlock(row, "WICKETS", "0", 120);
			avgValue = StatBlock(row, "AVG SPEED", "-", 140);
			topValue = StatBlock(row, "TOP SPEED", "-", 140);
		}

		private TextMeshProUGUI StatBlock(RectTransform parent, string caption, string value, float width)
		{
			var block = HudStyle.Rect(caption, parent);
			block.gameObject.AddComponent<LayoutElement>().preferredWidth = width;
			var cap = HudStyle.Text(block, "Caption", caption, 14, HudStyle.TextDim, TextAlignmentOptions.Center);
			cap.rectTransform.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -2), new Vector2(width, 20));
			cap.characterSpacing = 3f;
			var val = HudStyle.Text(block, "Value", value, 34, HudStyle.TextMain, TextAlignmentOptions.Center, true);
			val.rectTransform.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 0), new Vector2(width, 44));
			return val;
		}

		private void BuildBanner()
		{
			var banner = HudStyle.Panel("Phase Banner", Main, new Color(0f, 0f, 0f, 0.55f)).rectTransform;
			banner.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -124), new Vector2(820, 70));
			banner.GetComponent<Image>().raycastTarget = false;

			bannerTitle = HudStyle.Text(banner, "Title", "", 30, HudStyle.Gold, TextAlignmentOptions.Center, true);
			bannerTitle.rectTransform.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -4), new Vector2(700, 36));
			bannerSub = HudStyle.Text(banner, "Sub", "", 17, HudStyle.TextMain, TextAlignmentOptions.Center);
			bannerSub.rectTransform.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 6), new Vector2(780, 24));

			var pill = HudStyle.Panel("Timer", banner, HudStyle.PanelLight, 2.5f);
			pill.raycastTarget = false;
			timerPill = pill.rectTransform;
			timerPill.Place(new Vector2(1, 0.5f), new Vector2(0, 0.5f), new Vector2(12, 0), new Vector2(92, 70));
			timerFill = HudStyle.Panel("Fill", timerPill, HudStyle.Green, 2.5f);
			timerFill.raycastTarget = false;
			timerFill.rectTransform.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 6), new Vector2(76, 6));
			timerText = HudStyle.Text(timerPill, "Text", "15", 36, HudStyle.TextMain, TextAlignmentOptions.Center, true);
			timerText.rectTransform.Stretch(0, 0, 0, 8);
		}

		private void BuildCameraPanel()
		{
			var panel = HudStyle.Panel("Camera Panel", Main, HudStyle.PanelBg).rectTransform;
			panel.Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-28, -28), new Vector2(520, 166));

			var caption = HudStyle.Text(panel, "Caption", "CAMERA VIEW  <color=#FFC933>[C]</color>", 17, HudStyle.TextDim);
			caption.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -12), new Vector2(300, 24));
			caption.characterSpacing = 3f;

			var help = HudStyle.MakeButton(panel, "Help", "?", 22, HudStyle.ButtonBg, out _, out _, true);
			((RectTransform)help.transform).Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-62, -8), new Vector2(40, 34));
			help.onClick.AddListener(() => { ClearSelection(); ToggleHelp(true); });

			var pause = HudStyle.MakeButton(panel, "Pause", "II", 20, HudStyle.ButtonBg, out _, out _, true);
			((RectTransform)pause.transform).Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-14, -8), new Vector2(40, 34));
			pause.onClick.AddListener(() => { ClearSelection(); SetPaused(true); });

			var row = HudStyle.Rect("Views", panel);
			row.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 12), new Vector2(496, 104));
			var viewGrid = row.gameObject.AddComponent<GridLayoutGroup>();
			viewGrid.cellSize = new Vector2(118, 48);
			viewGrid.spacing = new Vector2(8, 8);
			viewGrid.childAlignment = TextAnchor.MiddleCenter;
			viewGrid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
			viewGrid.constraintCount = 4;
			foreach (CameraView view in CameraViewManager.AllViews)
			{
				CameraView v = view;
				var btn = HudStyle.MakeButton(row, v.ToString(), CameraViewManager.ViewName(v), 16, HudStyle.ButtonBg, out var bg, out var label);
				btn.onClick.AddListener(() =>
				{
					ClearSelection();
					CameraViewManager.Instance?.SetView(v);
				});
				cameraButtons.Add((v, bg, label));
			}
		}

		private void BuildDock()
		{
			// Left-bottom: bowling side + delivery selection (keeps the pitch centre clear)
			var dock = HudStyle.Panel("Bowling Controls", Main, HudStyle.PanelBg).rectTransform;
			dock.Place(new Vector2(0, 0), new Vector2(0, 0), new Vector2(28, 28), new Vector2(470, 262));

			var sideCap = HudStyle.Text(dock, "Side Caption", "BOWLING SIDE  <color=#FFC933>[TAB]</color>", 15, HudStyle.TextDim);
			sideCap.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -10), new Vector2(400, 22));
			sideCap.characterSpacing = 2f;

			sideOverBtn = HudStyle.MakeButton(dock, "Over", "OVER THE WICKET", 16, HudStyle.ButtonBg, out sideOverBg, out sideOverLabel);
			((RectTransform)sideOverBtn.transform).Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(16, -36), new Vector2(214, 46));
			sideOverBtn.onClick.AddListener(() => { ClearSelection(); SelectSide(true); });

			sideAroundBtn = HudStyle.MakeButton(dock, "Around", "AROUND THE WICKET", 16, HudStyle.ButtonBg, out sideAroundBg, out sideAroundLabel);
			((RectTransform)sideAroundBtn.transform).Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-16, -36), new Vector2(214, 46));
			sideAroundBtn.onClick.AddListener(() => { ClearSelection(); SelectSide(false); });

			var div = HudStyle.Panel("Divider", dock, new Color(1, 1, 1, 0.08f), 4f);
			div.raycastTarget = false;
			div.rectTransform.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 0.5f), new Vector2(0, -98), new Vector2(436, 3));

			var delCap = HudStyle.Text(dock, "Delivery Caption", "DELIVERY  <color=#FFC933>[1-4]</color>", 15, HudStyle.TextDim);
			delCap.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -108), new Vector2(400, 22));
			delCap.characterSpacing = 2f;
			deliveryRow = HudStyle.Rect("Delivery Buttons", dock);
			deliveryRow.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -134), new Vector2(438, 104));
			var grid = deliveryRow.gameObject.AddComponent<GridLayoutGroup>();
			grid.cellSize = new Vector2(214, 46);
			grid.spacing = new Vector2(10, 10);
			grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
			grid.constraintCount = 2;

			// Right-bottom: big BOWL button
			bowlBtn = HudStyle.MakeButton(Main, "Bowl", "", 10, HudStyle.Green, out bowlBg, out _);
			((RectTransform)bowlBtn.transform).Place(new Vector2(1, 0), new Vector2(1, 0), new Vector2(-28, 28), new Vector2(300, 140));
			bowlBg.pixelsPerUnitMultiplier = 1f;
			bowlLabel = HudStyle.Text(bowlBtn.transform, "Title", "BOWL", 58, Color.white, TextAlignmentOptions.Center, true);
			bowlLabel.rectTransform.Stretch(0, 0, 8, 38);
			bowlSub = HudStyle.Text(bowlBtn.transform, "Sub", "P / SPACE", 16, new Color(1, 1, 1, 0.85f), TextAlignmentOptions.Center);
			bowlSub.rectTransform.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 12), new Vector2(290, 24));
			bowlBtn.onClick.AddListener(() =>
			{
				ClearSelection();
				if (session != null && !session.LockPace()) session.RequestBowl();
			});
		}

		private void BuildLastBallCard()
		{
			var card = HudStyle.Panel("Last Ball", Main, HudStyle.PanelBg).rectTransform;
			card.Place(new Vector2(1, 0), new Vector2(1, 0), new Vector2(-28, 184), new Vector2(300, 186));
			lastCard = card.gameObject.AddComponent<CanvasGroup>();
			lastCard.alpha = 0f;
			card.GetComponent<Image>().raycastTarget = false;

			lastHeader = HudStyle.Text(card, "Header", "LAST BALL", 16, HudStyle.TextDim);
			lastHeader.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -12), new Vector2(300, 22));
			lastHeader.characterSpacing = 3f;

			lastSpeed = HudStyle.Text(card, "Speed", "-", 50, HudStyle.TextMain, TextAlignmentOptions.Left, true);
			lastSpeed.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(16, -34), new Vector2(310, 58));

			lastLength = HudStyle.Text(card, "Length", "", 17, HudStyle.TextMain);
			lastLength.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -96), new Vector2(310, 22));
			lastDelivery = HudStyle.Text(card, "Delivery", "", 17, HudStyle.TextMain);
			lastDelivery.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -120), new Vector2(310, 22));

			lastResultBg = HudStyle.Panel("Result", card, HudStyle.PanelLight, 2.5f);
			lastResultBg.raycastTarget = false;
			lastResultBg.rectTransform.Place(new Vector2(0, 0), new Vector2(0, 0), new Vector2(16, 12), new Vector2(150, 30));
			lastResult = HudStyle.Text(lastResultBg.transform, "Text", "DOT BALL", 18, Color.white, TextAlignmentOptions.Center, true);
		}

		private void BuildToast()
		{
			var bg = HudStyle.Panel("Toast", canvas.transform, new Color(0, 0, 0, 0.75f));
			bg.raycastTarget = false;
			toastBg = bg;
			toastRoot = bg.rectTransform;
			toastRoot.Place(new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0, 120), new Vector2(720, 150));
			toastGroup = bg.gameObject.AddComponent<CanvasGroup>();
			toastGroup.alpha = 0f;
			toastGroup.blocksRaycasts = false;
			toastTitle = HudStyle.Text(toastRoot, "Title", "", 76, HudStyle.Gold, TextAlignmentOptions.Center, true);
			toastTitle.rectTransform.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -6), new Vector2(700, 90));
			toastSub = HudStyle.Text(toastRoot, "Sub", "", 20, HudStyle.TextMain, TextAlignmentOptions.Center);
			toastSub.rectTransform.Place(new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 16), new Vector2(700, 30));
		}

		private RectTransform Modal(string name, Vector2 size, string title, out GameObject root, System.Action onClose)
		{
			var backdrop = HudStyle.Rect(name, canvas.transform).Stretch();
			var bd = backdrop.gameObject.AddComponent<Image>();
			bd.color = HudStyle.Backdrop;
			root = backdrop.gameObject;

			var panel = HudStyle.Panel("Panel", backdrop, new Color(0.05f, 0.08f, 0.14f, 0.98f)).rectTransform;
			panel.Place(new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, size);

			var t = HudStyle.Text(panel, "Title", title, 46, HudStyle.TextMain, TextAlignmentOptions.Left, true);
			t.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(36, -20), new Vector2(size.x - 140, 60));

			var close = HudStyle.MakeButton(panel, "Close", "X", 26, HudStyle.ButtonBg, out _, out _, true);
			((RectTransform)close.transform).Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-24, -24), new Vector2(52, 52));
			close.onClick.AddListener(() => { ClearSelection(); onClose(); });

			root.SetActive(false);
			return panel;
		}

		private void BuildBowlerModal()
		{
			var panel = Modal("Bowler Select", new Vector2(1300, 760), "SELECT YOUR BOWLER", out bowlerModal, () => ToggleBowlerModal(false));

			var sub = HudStyle.Text(panel, "Sub", "Each bowler remembers his bowling side. Pick a pace or spin option for the next delivery.", 18, HudStyle.TextDim);
			sub.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(38, -82), new Vector2(1200, 26));

			RectTransform paceCol = BowlerColumn(panel, "PACE ATTACK", BowlingSideMarkers.PaceColor, new Vector2(36, -124));
			RectTransform spinCol = BowlerColumn(panel, "SPIN ATTACK", BowlingSideMarkers.SpinColor, new Vector2(666, -124));

			var controller = session != null ? session.Controller : null;
			if (controller == null || controller.availableBowlerPrefabs == null) return;

			for (int i = 0; i < controller.availableBowlerPrefabs.Length; i++)
			{
				GameObject prefab = controller.availableBowlerPrefabs[i];
				if (prefab == null) continue;
				BowlerInfo info = BowlingSession.Describe(prefab);
				RectTransform list = info.Category == BowlerCategory.Spin ? spinCol : paceCol;
				Color accent = info.Category == BowlerCategory.Spin ? BowlingSideMarkers.SpinColor : BowlingSideMarkers.PaceColor;

				var btn = HudStyle.MakeButton(list, info.Name, "", 10, HudStyle.PanelLight, out var bg, out var dummy);
				Destroy(dummy.gameObject);
				btn.gameObject.AddComponent<LayoutElement>().preferredHeight = 128;
				bg.pixelsPerUnitMultiplier = 1f;

				var outline = HudStyle.Panel("Selected Outline", btn.transform, HudStyle.Gold, 1f);
				outline.raycastTarget = false;
				outline.rectTransform.Stretch(-3, -3, -3, -3);
				outline.transform.SetAsFirstSibling();
				outline.enabled = false;

				var stripe = HudStyle.Panel("Stripe", btn.transform, accent, 3f);
				stripe.raycastTarget = false;
				stripe.rectTransform.Place(new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(10, 0), new Vector2(7, 104));

				var portrait = PortraitFrame(btn.transform, accent, new Vector2(26, -12), 104f, out _);
				portrait.texture = BowlerPortraits.Get(prefab);
				portrait.enabled = portrait.texture != null;

				var name = HudStyle.Text(btn.transform, "Name", info.Name.ToUpperInvariant(), 30, HudStyle.TextMain, TextAlignmentOptions.Left, true);
				name.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(144, -10), new Vector2(316, 40));
				name.enableAutoSizing = true;
				name.fontSizeMin = 20f;
				name.fontSizeMax = 30f;
				name.overflowMode = TextOverflowModes.Ellipsis;

				var style = HudStyle.Text(btn.transform, "Style", info.Style, 18, accent);
				style.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(145, -52), new Vector2(330, 24));

				var profile = prefab.GetComponent<BowlerProfile>();
				string deliveries = "";
				if (profile != null)
				{
					var list2 = profile.GetSelectableDeliveries();
					for (int d = 0; d < list2.Count && d < 4; d++)
					{
						deliveries += (d > 0 ? "  •  " : "") + BowlingSession.DeliveryName(list2[d]);
					}
				}
				var del = HudStyle.Text(btn.transform, "Deliveries", deliveries, 15, HudStyle.TextDim);
				del.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(145, -84), new Vector2(440, 22));

				var tagBg = HudStyle.Panel("Tag", btn.transform, HudStyle.Gold, 2.5f);
				tagBg.raycastTarget = false;
				tagBg.rectTransform.Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-14, -14), new Vector2(116, 28));
				var tag = HudStyle.Text(tagBg.transform, "Text", "IN ATTACK", 16, Color.black, TextAlignmentOptions.Center, true);

				int index = i;
				btn.onClick.AddListener(() =>
				{
					ClearSelection();
					if (session != null && session.ChangeBowler(index))
					{
						ToggleBowlerModal(false);
						var bi = session.CurrentInfo;
						ShowToast("NEW BOWLER", $"{bi.Name.ToUpperInvariant()}  •  {bi.Style}  •  {session.CurrentSideLabel}",
							bi.Category == BowlerCategory.Spin ? BowlingSideMarkers.SpinColor : BowlingSideMarkers.PaceColor, 1.6f, false);
					}
				});
				bowlerCards.Add((index, bg, outline, tag));
			}
		}

		private RectTransform BowlerColumn(RectTransform panel, string title, Color accent, Vector2 pos)
		{
			var header = HudStyle.Text(panel, title, title, 26, accent, TextAlignmentOptions.Left, true);
			header.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), pos, new Vector2(598, 36));
			header.characterSpacing = 3f;

			var col = HudStyle.Rect(title + " List", panel);
			col.Place(new Vector2(0, 1), new Vector2(0, 1), pos + new Vector2(0, -44), new Vector2(598, 580));
			var v = HudStyle.Column(col, 12);
			v.childForceExpandHeight = false;
			return col;
		}

		/// <summary>Square character portrait with a coloured rim, anchored top-left at <paramref name="pos"/>.</summary>
		private static RawImage PortraitFrame(Transform parent, Color accent, Vector2 pos, float size, out Image frame)
		{
			frame = HudStyle.Panel("Portrait", parent, accent, 2.5f);
			frame.raycastTarget = false;
			frame.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), pos, new Vector2(size, size));

			var inner = HudStyle.Panel("Mask", frame.transform, new Color(0.07f, 0.11f, 0.19f, 1f), 2.5f);
			inner.raycastTarget = false;
			inner.rectTransform.Stretch(3, 3, 3, 3);
			inner.gameObject.AddComponent<Mask>().showMaskGraphic = true;

			var img = new GameObject("Image", typeof(RectTransform), typeof(RawImage)).GetComponent<RawImage>();
			img.transform.SetParent(inner.transform, false);
			((RectTransform)img.transform).Stretch();
			img.raycastTarget = false;
			return img;
		}

		/// <summary>Portrait for the bowler in attack (rendered from his prefab, not the live instance).</summary>
		private Texture CurrentPortrait(BowlerInfo info)
		{
			Texture t = BowlerPortraits.Get(info.Key);
			if (t != null) return t;
			var prefabs = session != null && session.Controller != null ? session.Controller.availableBowlerPrefabs : null;
			if (prefabs != null)
				foreach (var p in prefabs)
					if (p != null && p.name == info.Key) return BowlerPortraits.Get(p);
			return null;
		}

		private void BuildHelpModal()
		{
			var panel = Modal("Controls", new Vector2(900, 640), "CONTROLS", out helpModal, () => ToggleHelp(false));
			string[,] rows =
			{
				{ "DRAG TARGET", "Set your line & length on the pitch" },
				{ "TAP SPEED METER", "Lock your pace (km/h)" },
				{ "P  /  SPACE  /  ENTER", "Bowl (when READY TO BOWL)" },
				{ "TAB  or  PITCH MARKERS", "Over / around the wicket" },
				{ "1  -  4", "Choose delivery type" },
				{ "B", "Change bowler (pace or spin)" },
				{ "C", "Cycle camera view" },
				{ "H", "Show these controls" },
				{ "ESC", "Pause menu" },
			};
			var list = HudStyle.Rect("List", panel);
			list.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -100), new Vector2(820, 500));
			HudStyle.Column(list, 8);
			for (int i = 0; i < rows.GetLength(0); i++)
			{
				var row = HudStyle.Panel("Row", list, HudStyle.PanelLight, 2f).rectTransform;
				row.GetComponent<Image>().raycastTarget = false;
				row.gameObject.AddComponent<LayoutElement>().preferredHeight = 46;
				var k = HudStyle.Text(row, "Key", rows[i, 0], 22, HudStyle.Gold, TextAlignmentOptions.Left, true);
				k.rectTransform.Stretch(20, 420, 0, 0);
				var d = HudStyle.Text(row, "Desc", rows[i, 1], 19, HudStyle.TextMain, TextAlignmentOptions.Left);
				d.rectTransform.Stretch(380, 10, 0, 0);
			}
		}

		private void BuildPauseModal()
		{
			var panel = Modal("Pause", new Vector2(560, 460), "PAUSED", out pauseModal, () => SetPaused(false));
			var col = HudStyle.Rect("Buttons", panel);
			col.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -110), new Vector2(460, 300));
			HudStyle.Column(col, 14);

			AddMenuButton(col, "RESUME", HudStyle.Green, () => SetPaused(false));
			AddMenuButton(col, "CONTROLS", HudStyle.ButtonBg, () => { SetPaused(false); ToggleHelp(true); });
			AddMenuButton(col, "RESET STATS", HudStyle.ButtonBg, () =>
			{
				session?.ResetStats();
				SetPaused(false);
				ShowToast("STATS RESET", "Fresh spell - good luck!", HudStyle.Gold, 1.4f, false);
			});
		}

		private void AddMenuButton(RectTransform parent, string text, Color color, System.Action action)
		{
			var btn = HudStyle.MakeButton(parent, text, text, 30, color, out _, out _, true);
			btn.gameObject.AddComponent<LayoutElement>().preferredHeight = 76;
			btn.onClick.AddListener(() => { ClearSelection(); action(); });
		}

		// =====================================================================
		// Update / refresh
		// =====================================================================

		private void Update()
		{
			if (session == null)
			{
				session = BowlingSession.Instance;
				if (session == null) return;
			}

			HandleKeys();

			// Wide screens scale by height, narrow ones by width so the top panels never overlap
			float aspect = Screen.height > 0 ? (float)Screen.width / Screen.height : 1.78f;
			scaler.matchWidthOrHeight = aspect >= 1.77f ? 1f : 0f;

			string state = session.State;
			GameObject bowler = session.CurrentBowler;
			bool spawn01 = session.IsOnSpawn01;
			DeliveryType delivery = session.CurrentDelivery;

			if (bowler != lastBowler || spawn01 != lastSpawn01 || delivery != lastDeliveryType || state != lastState)
			{
				bool bowlerChanged = bowler != lastBowler;
				lastBowler = bowler;
				lastSpawn01 = spawn01;
				lastDeliveryType = delivery;
				lastState = state;
				RefreshSetup(bowlerChanged);
			}

			var cvm = CameraViewManager.Instance;
			if (cvm != null && cvm.Current != lastView)
			{
				lastView = cvm.Current;
				RefreshCameraButtons();
			}

			// Fade the HUD in once the intro camera is done
			float targetAlpha = state == "IntroCam" || state == "None" ? 0f : 1f;
			mainGroup.alpha = Mathf.MoveTowards(mainGroup.alpha, targetAlpha, Time.unscaledDeltaTime * 3f);
			mainGroup.blocksRaycasts = mainGroup.alpha > 0.5f;

			UpdateBanner(state);
			UpdateBowlButton(state);
			paceMeter?.Tick(state);
			UpdateInteractable();
		}

		private void HandleKeys()
		{
			if (Input.GetKeyDown(KeyCode.Escape))
			{
				if (bowlerModal.activeSelf) ToggleBowlerModal(false);
				else if (helpModal.activeSelf) ToggleHelp(false);
				else SetPaused(!paused);
				return;
			}
			if (paused) return;
			if (session != null && !session.InputBlocked && session.State != "Bowling") conditionsPanel?.HandleKeys();

			if (Input.GetKeyDown(KeyCode.B))
			{
				ToggleBowlerModal(!bowlerModal.activeSelf);
			}
			if (Input.GetKeyDown(KeyCode.H))
			{
				ToggleHelp(!helpModal.activeSelf);
			}
		}

		private void RefreshSetup()
		{
			RefreshSetup(true);
		}

		private void RefreshSetup(bool rebuildDeliveries)
		{
			if (session == null) return;
			BowlerInfo info = session.CurrentInfo;
			Color accent = info.Category == BowlerCategory.Spin ? BowlingSideMarkers.SpinColor : BowlingSideMarkers.PaceColor;

			bowlerName.text = info.Name.ToUpperInvariant();
			bowlerStyle.text = $"{info.Style.ToUpperInvariant()}   <color=#{HudStyle.Hex(accent)}>•</color>   {session.CurrentSideLabel}";
			cardAccent.color = accent;
			badgeBg.color = accent;
			badgeText.text = info.ShortType;
			cardPortraitFrame.color = accent;
			cardPortrait.texture = CurrentPortrait(info);
			cardPortrait.enabled = cardPortrait.texture != null;

			// Side buttons (map "over"/"around" onto the right spawn point for this bowler)
			bool overIsSpawn01 = session.IsOverTheWicket(true);
			bool onOver = session.IsOnSpawn01 == overIsSpawn01;
			sideOverBg.color = onOver ? accent : HudStyle.ButtonBg;
			sideAroundBg.color = !onOver ? accent : HudStyle.ButtonBg;
			sideOverLabel.color = onOver ? Color.black : HudStyle.TextMain;
			sideAroundLabel.color = !onOver ? Color.black : HudStyle.TextMain;

			if (rebuildDeliveries || deliveryButtons.Count == 0) RebuildDeliveryButtons();
			DeliveryType current = session.CurrentDelivery;
			foreach (var d in deliveryButtons)
			{
				bool sel = d.type == current;
				d.bg.color = sel ? HudStyle.Gold : HudStyle.ButtonBg;
				d.label.color = sel ? Color.black : HudStyle.TextMain;
			}

			RefreshBowlerCards();
			RefreshStats();
		}

		private void RebuildDeliveryButtons()
		{
			foreach (var d in deliveryButtons)
			{
				if (d.btn != null) Destroy(d.btn.gameObject);
			}
			deliveryButtons.Clear();

			var options = session.GetDeliveryOptions();
			for (int i = 0; i < options.Count; i++)
			{
				DeliveryType t = options[i];
				var btn = HudStyle.MakeButton(deliveryRow, t.ToString(), $"<color=#FFC933>{i + 1}</color>  {BowlingSession.DeliveryName(t)}", 18, HudStyle.ButtonBg, out var bg, out var label);
				btn.onClick.AddListener(() =>
				{
					ClearSelection();
					session.SetDelivery(t);
				});
				deliveryButtons.Add((t, btn, bg, label));
			}
		}

		private void RefreshCameraButtons()
		{
			var cvm = CameraViewManager.Instance;
			foreach (var c in cameraButtons)
			{
				bool sel = cvm != null && cvm.Current == c.view;
				c.bg.color = sel ? HudStyle.Gold : HudStyle.ButtonBg;
				c.label.color = sel ? Color.black : HudStyle.TextMain;
			}
		}

		private void RefreshBowlerCards()
		{
			int selected = session.Controller != null ? session.Controller.GetSelectedBowlerIndex() : -1;
			foreach (var card in bowlerCards)
			{
				bool sel = card.index == selected;
				card.outline.enabled = sel;
				card.tag.transform.parent.gameObject.SetActive(sel);
			}
		}

		private void RefreshStats()
		{
			if (session == null) return;
			oversValue.text = session.OversText;
			wicketsValue.text = session.Wickets.ToString();
			avgValue.text = session.BallsBowled > 0 ? $"{session.AverageSpeedKmh:0}<size=55%> KM/H</size>" : "-";
			topValue.text = session.TopSpeedKmh > 0 ? $"{session.TopSpeedKmh:0}<size=55%> KM/H</size>" : "-";

			var over = session.CurrentOver;
			bool overFinished = over.Count >= BowlingSession.BallsPerOver && session.BallsBowled % BowlingSession.BallsPerOver == 0;
			for (int i = 0; i < overDots.Length; i++)
			{
				if (i < over.Count)
				{
					bool w = over[i].Wicket;
					overDots[i].color = w ? HudStyle.Red : new Color(0.85f, 0.88f, 0.95f, overFinished ? 0.6f : 1f);
					overDotLabels[i].text = w ? "W" : "•";
					overDotLabels[i].color = w ? Color.white : new Color(0.1f, 0.12f, 0.18f);
				}
				else
				{
					overDots[i].color = HudStyle.PanelLight;
					overDotLabels[i].text = "";
				}
			}

			var last = session.LastDelivery;
			if (last != null)
			{
				lastCard.alpha = 1f;
				lastHeader.text = $"LAST BALL  <color=#FFFFFF>{last.OverBall}</color>";
				lastSpeed.text = $"{last.SpeedKmh:0}<size=45%> KM/H</size>";
				lastLength.text = $"<color=#A3B3CC>LENGTH</color>   {BowlingSession.LengthName(last.Length)}";
				lastDelivery.text = $"<color=#A3B3CC>DELIVERY</color>   {BowlingSession.DeliveryName(last.Delivery)}";
				lastResult.text = last.Wicket ? "WICKET!" : "DOT BALL";
				lastResultBg.color = last.Wicket ? HudStyle.Red : HudStyle.PanelLight;
			}
			else
			{
				lastCard.alpha = 0f;
			}
		}

		private void UpdateBanner(string state)
		{
			string title, sub;
			bool showTimer = false;
			switch (state)
			{
				case "PitchCam":
					title = "SET LINE & LENGTH";
					sub = "Drag the target on the pitch  •  Tap the speed meter to lock your pace";
					showTimer = true;
					break;
				case "CameraFollow":
					title = "READY TO BOWL";
					sub = "Press BOWL (P / Space)  •  TAB switches side  •  C changes camera";
					break;
				case "Bowling":
					title = "DELIVERY IN PROGRESS";
					sub = $"{session.CurrentInfo.Name.ToUpperInvariant()}  •  {BowlingSession.DeliveryName(session.CurrentDelivery)}  •  {session.CurrentSideLabel}";
					break;
				case "Failed":
					title = "TIME UP!";
					sub = "You ran out of time - next ball coming up";
					break;
				default:
					title = "GET READY";
					sub = "Warming up the bowler...";
					break;
			}
			if (bannerTitle.text != title) bannerTitle.text = title;
			if (bannerSub.text != sub) bannerSub.text = sub;

			var ps = session.PitchState;
			showTimer &= ps != null;
			if (timerPill.gameObject.activeSelf != showTimer) timerPill.gameObject.SetActive(showTimer);
			if (showTimer)
			{
				float remaining = ps.TimeRemaining;
				float frac = ps.TimeLimit > 0 ? remaining / ps.TimeLimit : 0f;
				string t = Mathf.CeilToInt(remaining).ToString();
				if (timerText.text != t) timerText.text = t;
				timerFill.rectTransform.sizeDelta = new Vector2(76f * frac, 6f);
				Color c = frac > 0.5f ? HudStyle.Green : (frac > 0.25f ? HudStyle.Gold : HudStyle.Red);
				timerFill.color = c;
				timerText.color = frac > 0.25f ? HudStyle.TextMain : HudStyle.Red;
			}
		}

		private void UpdateBowlButton(string state)
		{
			bool canBowl = session.CanBowl && !session.InputBlocked;
			string title, sub;
			Color color;
			switch (state)
			{
				case "CameraFollow":
					title = "BOWL"; sub = "P / SPACE"; color = HudStyle.Green; break;
				case "PitchCam":
					title = "SET PACE"; sub = "TAP METER / SPACE"; color = HudStyle.Gold; canBowl = !session.InputBlocked; break;
				case "Bowling":
					title = "IN PLAY"; sub = "WATCH THE BALL"; color = HudStyle.Disabled; break;
				default:
					title = "WAIT"; sub = "GET READY"; color = HudStyle.Disabled; break;
			}
			if (bowlLabel.text != title) bowlLabel.text = title;
			if (bowlSub.text != sub) bowlSub.text = sub;
			bowlBtn.interactable = canBowl;
			if (canBowl)
			{
				float pulse = 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 5f);
				bowlBg.color = Color.Lerp(color, Color.white, 0.12f * pulse);
				bowlBtn.transform.localScale = Vector3.one * (1f + 0.025f * pulse);
			}
			else
			{
				bowlBg.color = color;
				bowlBtn.transform.localScale = Vector3.one;
			}
		}

		private void UpdateInteractable()
		{
			bool setup = session.CanChangeSetup && !session.InputBlocked;
			changeBowlerBtn.interactable = setup;
			sideOverBtn.interactable = setup;
			sideAroundBtn.interactable = setup;
			bool deliveryOk = session.State != "Bowling" && !session.InputBlocked;
			foreach (var d in deliveryButtons)
			{
				if (d.btn != null) d.btn.interactable = deliveryOk;
			}
		}

		// =====================================================================
		// Actions
		// =====================================================================

		private void SelectSide(bool over)
		{
			if (session == null) return;
			bool overIsSpawn01 = session.IsOverTheWicket(true);
			session.SetSide(over ? overIsSpawn01 : !overIsSpawn01);
		}

		private void ToggleBowlerModal(bool open)
		{
			if (open && (session == null || !session.CanChangeSetup || paused)) return;
			if (open && helpModal.activeSelf) helpModal.SetActive(false);
			bowlerModal.SetActive(open);
			if (open) RefreshBowlerCards();
			UpdateBlocking();
		}

		private void ToggleHelp(bool open)
		{
			if (open && bowlerModal.activeSelf) bowlerModal.SetActive(false);
			helpModal.SetActive(open);
			UpdateBlocking();
		}

		private void SetPaused(bool pause)
		{
			paused = pause;
			pauseModal.SetActive(pause);
			if (pause)
			{
				bowlerModal.SetActive(false);
				helpModal.SetActive(false);
			}
			Time.timeScale = pause ? 0f : 1f;
			AudioListener.pause = pause;
			UpdateBlocking();
		}

		private void UpdateBlocking()
		{
			if (session != null)
			{
				session.InputBlocked = paused || bowlerModal.activeSelf || helpModal.activeSelf;
			}
		}

		private static void ClearSelection()
		{
			// Keep SPACE/ENTER from re-clicking the last pressed button
			if (EventSystem.current != null) EventSystem.current.SetSelectedGameObject(null);
		}

		// =====================================================================
		// Events
		// =====================================================================

		private void OnDeliveryCompleted(DeliveryRecord record)
		{
			RefreshStats();
		}

		private void OnWicketHit()
		{
			RefreshStats();
			ShowToast("WICKET!", "Bowled him! The stumps are shattered", HudStyle.Red, 2.2f, true);
		}

		private void OnOverCompleted(int overNumber)
		{
			int w = 0;
			float sum = 0;
			foreach (var r in session.CurrentOver)
			{
				if (r.Wicket) w++;
				sum += r.SpeedKmh;
			}
			float avg = session.CurrentOver.Count > 0 ? sum / session.CurrentOver.Count : 0;
			StartCoroutine(DelayedToast(1.2f, "OVER COMPLETE",
				$"Over {overNumber}:  {w} wkt  •  avg {avg:0} km/h   —   press B to change bowler", HudStyle.Gold, 3f));
		}

		private void OnViewChanged(CameraView view)
		{
			RefreshCameraButtons();
			string state = session != null ? session.State : "";
			string sub = state == "CameraFollow" || state == "Bowling" ? "" : "Active during the run-up and delivery";
			ShowToast(CameraViewManager.ViewName(view), sub, HudStyle.TextMain, 0.9f, false);
		}

		private IEnumerator DelayedToast(float delay, string title, string sub, Color color, float duration)
		{
			yield return new WaitForSecondsRealtime(delay);
			ShowToast(title, sub, color, duration, true);
		}

		private void ShowToast(string title, string sub, Color color, float duration, bool big)
		{
			if (toastRoutine != null) StopCoroutine(toastRoutine);
			toastRoutine = StartCoroutine(ToastRoutine(title, sub, color, duration, big));
		}

		private IEnumerator ToastRoutine(string title, string sub, Color color, float duration, bool big)
		{
			toastTitle.text = title;
			toastTitle.color = color;
			toastTitle.fontSize = big ? 84 : 46;
			toastSub.text = sub;
			toastRoot.sizeDelta = big ? new Vector2(900, 160) : new Vector2(760, 110);
			toastRoot.anchoredPosition = big ? new Vector2(0, 90) : new Vector2(0, 200);
			toastTitle.rectTransform.sizeDelta = new Vector2(880, big ? 100 : 58);
			toastBg.color = new Color(0, 0, 0, big ? 0.78f : 0.6f);

			float t = 0f;
			const float popIn = 0.18f;
			while (t < popIn)
			{
				t += Time.unscaledDeltaTime;
				float k = Mathf.Clamp01(t / popIn);
				toastGroup.alpha = k;
				toastRoot.localScale = Vector3.one * Mathf.Lerp(big ? 1.35f : 1.1f, 1f, 1f - (1f - k) * (1f - k));
				yield return null;
			}
			toastGroup.alpha = 1f;
			toastRoot.localScale = Vector3.one;

			yield return new WaitForSecondsRealtime(duration);

			t = 0f;
			const float fade = 0.35f;
			while (t < fade)
			{
				t += Time.unscaledDeltaTime;
				toastGroup.alpha = 1f - Mathf.Clamp01(t / fade);
				yield return null;
			}
			toastGroup.alpha = 0f;
			toastRoutine = null;
		}
	}
}
