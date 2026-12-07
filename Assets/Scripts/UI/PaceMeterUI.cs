using TMPro;
using UnityEngine;
using UnityEngine.UI;
using CricketGame.Gameplay;

namespace CricketGame.UI
{
	/// <summary>
	/// Bottom-centre pace meter (replaces the old vertical slider).
	/// A segmented LED bar sweeps through the current bowler's pace range; SPACE, the BOWL button
	/// or a click on the meter locks it. Pace and spin bowlers get their own range, colours and zones.
	/// Data comes from SpeedController (external meter mode).
	/// </summary>
	public class PaceMeterUI
	{
		private const int Segments = 32;
		private const float BarWidth = 640f;

		private static BowlingSession session => BowlingSession.Instance;
		private RectTransform root;
		private CanvasGroup group;
		private Image frame, glow, needle, needleGlow;
		private readonly Image[] segs = new Image[Segments];
		private RectTransform needleRt, barRt;
		private TextMeshProUGUI kmh, unit, title, range, hint;
		private readonly TextMeshProUGUI[] zoneLabels = new TextMeshProUGUI[3];
		private bool spinLook;
		private bool wasLocked;
		private float lockFlash;
		private float shownValue;
		private float lockedAt = -10f;
		private bool built;

		private static readonly Color PaceLow = new Color(0.20f, 0.85f, 0.45f);
		private static readonly Color PaceMid = new Color(1.00f, 0.80f, 0.20f);
		private static readonly Color PaceHigh = new Color(1.00f, 0.28f, 0.22f);
		private static readonly Color SpinLow = new Color(0.30f, 0.80f, 1.00f);
		private static readonly Color SpinMid = new Color(0.55f, 0.55f, 1.00f);
		private static readonly Color SpinHigh = new Color(0.85f, 0.40f, 1.00f);

		public PaceMeterUI(Transform parent)
		{

			Build(parent);
		}

		private void Build(Transform parent)
		{
			root = HudStyle.Rect("Pace Meter", parent);
			root.Place(new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 28f), new Vector2(760f, 158f));
			group = root.gameObject.AddComponent<CanvasGroup>();
			group.alpha = 0f;

			glow = HudStyle.AddImage(HudStyle.Rect("Glow", root).Stretch(-6, -6, -6, -6), new Color(1f, 0.8f, 0.2f, 0f), null, 1.2f, false);
			frame = HudStyle.AddImage(HudStyle.Rect("Frame", root).Stretch(), HudStyle.PanelBg, null, 1.2f, true);
			// Click anywhere on the meter to lock the pace
			var btn = frame.gameObject.AddComponent<Button>();
			btn.transition = Selectable.Transition.None;
			btn.navigation = new Navigation { mode = Navigation.Mode.None };
			btn.onClick.AddListener(() => { if (session != null) session.LockPace(); });

			title = HudStyle.Text(root, "Title", "PACE", 17, HudStyle.TextDim);
			title.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(24, -12), new Vector2(300, 24));
			title.characterSpacing = 3f;
			range = HudStyle.Text(root, "Range", "", 15, HudStyle.TextDim);
			range.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(24, -36), new Vector2(360, 22));

			kmh = HudStyle.Text(root, "Kmh", "0", 54, Color.white, TextAlignmentOptions.Right, true);
			kmh.rectTransform.Place(new Vector2(1, 1), new Vector2(1, 1), new Vector2(-92, -2), new Vector2(200, 62));
			unit = HudStyle.Text(root, "Unit", "KM/H", 17, HudStyle.TextDim, TextAlignmentOptions.Left);
			unit.rectTransform.Place(new Vector2(1, 1), new Vector2(0, 1), new Vector2(-86, -34), new Vector2(80, 24));
			unit.characterSpacing = 2f;

			// Segmented bar
			barRt = HudStyle.Rect("Bar", root);
			barRt.Place(new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 46f), new Vector2(BarWidth, 34f));
			float gap = 4f;
			float w = (BarWidth - gap * (Segments - 1)) / Segments;
			for (int i = 0; i < Segments; i++)
			{
				var s = HudStyle.Rect("Seg" + i, barRt);
				float h = Mathf.Lerp(18f, 34f, (float)i / (Segments - 1)); // rising bars read as "more pace"
				s.Place(new Vector2(0, 0), new Vector2(0, 0), new Vector2(i * (w + gap), 0f), new Vector2(w, h));
				segs[i] = HudStyle.AddImage(s, Color.white, null, 3f, false);
			}

			needleGlow = HudStyle.AddImage(HudStyle.Rect("NeedleGlow", barRt), new Color(1, 1, 1, 0.25f), null, 4f, false);
			needle = HudStyle.AddImage(HudStyle.Rect("Needle", barRt), Color.white, null, 4f, false);
			needleRt = needle.rectTransform;
			needleRt.Place(new Vector2(0, 0), new Vector2(0.5f, 0f), new Vector2(0, -6f), new Vector2(6f, 48f));
			needleGlow.rectTransform.Place(new Vector2(0, 0), new Vector2(0.5f, 0f), new Vector2(0, -9f), new Vector2(18f, 54f));

			// Zone labels under the bar
			for (int z = 0; z < 3; z++)
			{
				var t = HudStyle.Text(root, "Zone" + z, "", 13, new Color(1, 1, 1, 0.55f), TextAlignmentOptions.Center);
				t.rectTransform.Place(new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2((z - 1) * BarWidth / 3f, 26f), new Vector2(BarWidth / 3f, 18f));
				t.characterSpacing = 2f;
				zoneLabels[z] = t;
			}

			hint = HudStyle.Text(root, "Hint", "", 15, HudStyle.Gold, TextAlignmentOptions.Center);
			hint.rectTransform.Place(new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 6f), new Vector2(700f, 20f));
			hint.characterSpacing = 1.5f;

			ApplyLook(false);
			built = true;
		}

		private void ApplyLook(bool spin)
		{
			spinLook = spin;
			title.text = spin ? "SPIN PACE" : "PACE";
			zoneLabels[0].text = spin ? "FLIGHTED" : "MEDIUM";
			zoneLabels[1].text = spin ? "STOCK" : "FAST";
			zoneLabels[2].text = spin ? "QUICKER" : "EXPRESS";
		}

		private Color Ramp(float t)
		{
			Color a = spinLook ? SpinLow : PaceLow, b = spinLook ? SpinMid : PaceMid, c = spinLook ? SpinHigh : PaceHigh;
			return t < 0.5f ? Color.Lerp(a, b, t * 2f) : Color.Lerp(b, c, (t - 0.5f) * 2f);
		}

		/// <summary>Per-frame update from BowlingHUD.</summary>
		public void Tick(string state)
		{
			if (!built) return;
			var speed = session != null && session.Controller != null ? session.Controller.SpeedControllerRef : null;
			// Visible while setting pace; after the lock it shows the result briefly, then gets out of the run-up shot
			bool show = speed != null && speed.UsesExternalMeter &&
				(state == "PitchCam" || (state == "CameraFollow" && Time.unscaledTime - lockedAt < 1.4f));
			float dt = Time.unscaledDeltaTime;
			group.alpha = Mathf.MoveTowards(group.alpha, show ? 1f : 0f, dt * 5f);
			group.blocksRaycasts = show && state == "PitchCam";
			group.interactable = group.blocksRaycasts;
			if (speed == null || group.alpha <= 0.001f) { wasLocked = false; return; }

			bool spin = session.CurrentInfo.Category == BowlerCategory.Spin;
			if (spin != spinLook) ApplyLook(spin);

			float mult = speed.KmhMultiplier;
			range.text = $"{(spin ? "SPINNER" : "PACER")}  |  {Mathf.RoundToInt(speed.RangeMin * mult)}-{Mathf.RoundToInt(speed.RangeMax * mult)} km/h";

			bool locked = speed.IsSpeedSelected || state == "CameraFollow";
			float v = speed.MeterValue;
			shownValue = locked ? Mathf.Lerp(shownValue, v, 1f - Mathf.Exp(-dt * 30f)) : v;

			int lit = Mathf.Clamp(Mathf.CeilToInt(shownValue * Segments), 1, Segments);
			for (int i = 0; i < Segments; i++)
			{
				Color c = Ramp((float)i / (Segments - 1));
				c.a = i < lit ? 1f : 0.16f;
				segs[i].color = c;
			}

			float x = shownValue * BarWidth;
			needleRt.anchoredPosition = new Vector2(x, -6f);
			needleGlow.rectTransform.anchoredPosition = new Vector2(x, -9f);
			Color nc = Ramp(shownValue);
			needleGlow.color = new Color(nc.r, nc.g, nc.b, 0.45f);

			kmh.text = Mathf.RoundToInt(speed.GetPreciseSpeed() * mult).ToString();
			kmh.color = Color.Lerp(Color.white, nc, 0.35f);

			if (locked && !wasLocked) { lockFlash = 1f; lockedAt = Time.unscaledTime; }
			wasLocked = locked;
			lockFlash = Mathf.MoveTowards(lockFlash, 0f, dt * 2.2f);
			glow.color = new Color(1f, 0.8f, 0.2f, locked ? 0.35f + 0.5f * lockFlash : 0f);
			root.localScale = Vector3.one * (1f + 0.04f * lockFlash);

			if (state == "PitchCam" && !locked)
			{
				float blink = 0.65f + 0.35f * Mathf.Sin(Time.unscaledTime * 6f);
				hint.text = "SPACE  /  CLICK METER  -  LOCK PACE";
				hint.color = new Color(HudStyle.Gold.r, HudStyle.Gold.g, HudStyle.Gold.b, blink);
			}
			else
			{
				hint.text = "PACE LOCKED  -  SPACE TO BOWL";
				hint.color = HudStyle.Green;
			}
		}
	}
}
