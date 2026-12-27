using System;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using CricketGame.Audio;

namespace CricketGame.UI
{
	/// <summary>Small helpers for the portrait screens, on top of <see cref="HudStyle"/>. Reference size 1080 x 1920 upright; 1200 high when the phone lies on its side.</summary>
	public static class UiKit
	{
		public static readonly Color Navy = new Color(0.03f, 0.055f, 0.11f, 0.94f);
		public static readonly Color Card = new Color(0.09f, 0.13f, 0.22f, 0.97f);
		public static readonly Color CardLight = new Color(0.15f, 0.21f, 0.33f, 1f);
		public static readonly Color Dark = new Color(0.05f, 0.05f, 0.08f, 1f);

		/// <summary>The phone lies on its side.</summary>
		public static bool Wide => !Gameplay.CameraViewManager.Tall;

		private static Sprite star;

		public static Canvas MakeCanvas(string name, Transform parent, int order, out RectTransform safe)
		{
			var go = new GameObject(name, typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
			go.layer = 5;
			go.transform.SetParent(parent, false);
			var c = go.GetComponent<Canvas>();
			c.renderMode = RenderMode.ScreenSpaceOverlay;
			c.sortingOrder = order;
			var s = go.GetComponent<CanvasScaler>();
			s.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
			s.referenceResolution = new Vector2(1080, 1920);
			s.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
			safe = HudStyle.Rect("Safe area", go.transform).Stretch();
			safe.gameObject.AddComponent<SafeArea>();
			return c;
		}

		/// <summary>Anchored by fractions of the parent, with pixel insets.</summary>
		public static RectTransform Box(this RectTransform r, float x0, float y0, float x1, float y1, float inset = 0f)
		{
			r.anchorMin = new Vector2(x0, y0); r.anchorMax = new Vector2(x1, y1);
			r.pivot = new Vector2(0.5f, 0.5f);
			r.offsetMin = new Vector2(inset, inset); r.offsetMax = new Vector2(-inset, -inset);
			return r;
		}

		/// <summary>Full-width strip hanging from the top (y down) or standing on the bottom (y up).</summary>
		public static RectTransform Strip(this RectTransform r, bool top, float y, float height, float side = 0f)
		{
			r.anchorMin = new Vector2(0, top ? 1 : 0); r.anchorMax = new Vector2(1, top ? 1 : 0);
			r.pivot = new Vector2(0.5f, top ? 1 : 0);
			r.anchoredPosition = new Vector2(0, top ? -y : y);
			r.sizeDelta = new Vector2(-2f * side, height);
			return r;
		}

		public static TextMeshProUGUI Label(Transform parent, string text, float size, Color color, float x0, float y0, float x1, float y1,
			TextAlignmentOptions align = TextAlignmentOptions.Center, bool header = false, bool wrap = false)
		{
			var t = HudStyle.Text(parent, "Text", text, size, color, align, header);
			t.rectTransform.Box(x0, y0, x1, y1);
			t.textWrappingMode = wrap ? TextWrappingModes.Normal : TextWrappingModes.NoWrap;
			t.enableAutoSizing = true;
			t.fontSizeMax = size; t.fontSizeMin = Mathf.Min(20f, size * 0.55f);
			return t;
		}

		public static Button Btn(Transform parent, string text, float size, Color color, Action onClick, out TextMeshProUGUI label, bool header = true)
		{
			var b = HudStyle.MakeButton(parent, "Button " + text, text, size, color, out var bg, out label, header);
			label.rectTransform.Stretch(16, 16, 4, 4);
			label.enableAutoSizing = true; label.fontSizeMax = size; label.fontSizeMin = 18f;
			if (color.r + color.g > 1.5f || color.g > 0.7f) label.color = Dark;
			b.onClick.AddListener(() => { GameAudio.Click(); onClick?.Invoke(); });
			return b;
		}

		public static Image Panel(Transform parent, Color color, float corner = 1f) { return HudStyle.Panel("Panel", parent, color, corner); }

		public static RectTransform Fixed(this RectTransform r, float height)
		{
			var le = r.gameObject.AddComponent<LayoutElement>();
			le.minHeight = le.preferredHeight = height;
			return r;
		}

		/// <summary>Vertical scrolling list. Returns the content; add children with a fixed height.</summary>
		public static RectTransform ScrollList(Transform parent, float spacing, float bottomPad)
		{
			var view = HudStyle.Rect("Scroll", parent).Stretch();
			var img = view.gameObject.AddComponent<Image>();
			img.color = new Color(0, 0, 0, 0.004f);
			view.gameObject.AddComponent<RectMask2D>();
			var sr = view.gameObject.AddComponent<ScrollRect>();
			var content = HudStyle.Rect("Content", view);
			content.anchorMin = new Vector2(0, 1); content.anchorMax = new Vector2(1, 1); content.pivot = new Vector2(0.5f, 1);
			content.sizeDelta = Vector2.zero;
			var v = content.gameObject.AddComponent<VerticalLayoutGroup>();
			v.spacing = spacing; v.padding = new RectOffset(36, 36, 20, (int)bottomPad);
			v.childControlWidth = v.childControlHeight = true; v.childForceExpandWidth = true; v.childForceExpandHeight = false;
			content.gameObject.AddComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;
			sr.content = content; sr.viewport = view; sr.horizontal = false; sr.scrollSensitivity = 40f;
			return content;
		}

		public static void Clear(Transform t) { for (int i = t.childCount - 1; i >= 0; i--) { var g = t.GetChild(i).gameObject; g.SetActive(false); UnityEngine.Object.Destroy(g); } }

		public static Sprite Star
		{
			get
			{
				if (star != null) return star;
				const int S = 96;
				var tex = new Texture2D(S, S, TextureFormat.RGBA32, false) { name = "Star", wrapMode = TextureWrapMode.Clamp };
				var pts = new Vector2[10];
				for (int i = 0; i < 10; i++)
				{
					float a = Mathf.PI * 0.5f + i * Mathf.PI / 5f, r = i % 2 == 0 ? 46f : 20f;
					pts[i] = new Vector2(48 + Mathf.Cos(a) * r, 46 + Mathf.Sin(a) * r);
				}
				var px = new Color32[S * S];
				for (int y = 0; y < S; y++)
					for (int x = 0; x < S; x++)
					{
						int hits = 0;
						for (int s = 0; s < 4; s++) if (Inside(pts, x + 0.25f + 0.5f * (s % 2), y + 0.25f + 0.5f * (s / 2))) hits++;
						px[y * S + x] = new Color32(255, 255, 255, (byte)(hits * 63));
					}
				tex.SetPixels32(px); tex.Apply(false, true);
				star = Sprite.Create(tex, new Rect(0, 0, S, S), new Vector2(0.5f, 0.5f));
				return star;
			}
		}

		private static bool Inside(Vector2[] p, float x, float y)
		{
			bool c = false;
			for (int i = 0, j = p.Length - 1; i < p.Length; j = i++)
				if ((p[i].y > y) != (p[j].y > y) && x < (p[j].x - p[i].x) * (y - p[i].y) / (p[j].y - p[i].y) + p[i].x) c = !c;
			return c;
		}

		public static Image StarImage(Transform parent, bool on)
		{
			var i = HudStyle.AddImage(HudStyle.Rect("Star", parent), on ? HudStyle.Gold : new Color(1, 1, 1, 0.16f), Star, 1f, false);
			i.type = Image.Type.Simple; i.preserveAspect = true;
			return i;
		}

		public static void Stars(Transform parent, int n, float x0, float y0, float x1, float y1)
		{
			for (int i = 0; i < 3; i++) StarImage(parent, i < n).rectTransform.Box(Mathf.Lerp(x0, x1, i / 3f), y0, Mathf.Lerp(x0, x1, (i + 1) / 3f), y1, 3f);
		}

		/// <summary>True if this press began on a button or panel.</summary>
		public static bool PointerOverUi()
		{
			var es = EventSystem.current;
			if (es == null) return false;
			for (int i = 0; i < Input.touchCount; i++) if (es.IsPointerOverGameObject(Input.GetTouch(i).fingerId)) return true;
			return es.IsPointerOverGameObject();
		}
	}

	/// <summary>Keeps its rect inside the phone's safe area (notch, home bar) and picks width or height scaling.</summary>
	public class SafeArea : MonoBehaviour
	{
		private Rect last; private Vector2Int size; private bool wide;

		private void OnEnable() { last = new Rect(-1, -1, 0, 0); Apply(); }
		private void Update() { Apply(); }

		private void Apply()
		{
			var s = new Vector2Int(Screen.width, Screen.height);
			if ((Screen.safeArea == last && s == size && wide == UiKit.Wide) || s.x <= 0 || s.y <= 0) return;
			last = Screen.safeArea; size = s; wide = UiKit.Wide;
			var rt = (RectTransform)transform;
			rt.anchorMin = new Vector2(last.xMin / s.x, last.yMin / s.y);
			rt.anchorMax = new Vector2(last.xMax / s.x, last.yMax / s.y);
			rt.offsetMin = rt.offsetMax = Vector2.zero;
			var scaler = GetComponentInParent<CanvasScaler>();
			if (scaler == null) return;
			scaler.referenceResolution = new Vector2(1080, wide ? 1200 : 1920);
			scaler.matchWidthOrHeight = wide || (float)s.x / s.y > 0.5626f ? 1f : 0f;
		}
	}
}
