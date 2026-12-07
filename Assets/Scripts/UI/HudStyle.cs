using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace CricketGame.UI
{
	/// <summary>
	/// Shared colours, fonts and procedurally generated sprites for the bowling HUD.
	/// Nothing needs to be imported or assigned - everything is generated at runtime.
	/// </summary>
	public static class HudStyle
	{
		public static readonly Color PanelBg = new Color(0.035f, 0.06f, 0.11f, 0.88f);
		public static readonly Color PanelLight = new Color(0.10f, 0.14f, 0.22f, 0.95f);
		public static readonly Color ButtonBg = new Color(0.17f, 0.22f, 0.32f, 1f);
		public static readonly Color Gold = new Color(1f, 0.79f, 0.2f, 1f);
		public static readonly Color Green = new Color(0.13f, 0.75f, 0.36f, 1f);
		public static readonly Color Red = new Color(0.93f, 0.26f, 0.26f, 1f);
		public static readonly Color TextMain = new Color(0.96f, 0.97f, 1f, 1f);
		public static readonly Color TextDim = new Color(0.64f, 0.70f, 0.80f, 1f);
		public static readonly Color Disabled = new Color(0.30f, 0.33f, 0.40f, 1f);
		public static readonly Color Backdrop = new Color(0f, 0.01f, 0.03f, 0.78f);

		private static TMP_FontAsset headerFont;
		private static TMP_FontAsset bodyFont;
		private static Sprite rounded;
		private static Sprite circle;

		/// <summary>Condensed display font (Anton) with fallback to the TMP default.</summary>
		public static TMP_FontAsset HeaderFont
		{
			get
			{
				if (headerFont == null)
				{
					headerFont = Resources.Load<TMP_FontAsset>("Fonts & Materials/Anton SDF");
					if (headerFont == null) headerFont = BodyFont;
				}
				return headerFont;
			}
		}

		public static TMP_FontAsset BodyFont
		{
			get
			{
				if (bodyFont == null) bodyFont = TMP_Settings.defaultFontAsset;
				return bodyFont;
			}
		}

		/// <summary>9-sliced rounded rectangle.</summary>
		public static Sprite Rounded
		{
			get
			{
				if (rounded == null) rounded = CreateRounded(64, 22);
				return rounded;
			}
		}

		public static Sprite Circle
		{
			get
			{
				if (circle == null) circle = CreateRounded(64, 32, false);
				return circle;
			}
		}

		private static Sprite CreateRounded(int size, int radius, bool sliced = true)
		{
			var tex = new Texture2D(size, size, TextureFormat.RGBA32, false)
			{
				wrapMode = TextureWrapMode.Clamp,
				filterMode = FilterMode.Bilinear,
				name = sliced ? "HudRounded" : "HudCircle"
			};
			var px = new Color32[size * size];
			for (int y = 0; y < size; y++)
			{
				for (int x = 0; x < size; x++)
				{
					float cx = Mathf.Clamp(x + 0.5f, radius, size - radius);
					float cy = Mathf.Clamp(y + 0.5f, radius, size - radius);
					float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(cx, cy));
					float a = Mathf.Clamp01(radius - d + 0.5f);
					px[y * size + x] = new Color32(255, 255, 255, (byte)(a * 255));
				}
			}
			tex.SetPixels32(px);
			tex.Apply(false, true);
			Vector4 border = sliced ? new Vector4(radius + 2, radius + 2, radius + 2, radius + 2) : Vector4.zero;
			return Sprite.Create(tex, new UnityEngine.Rect(0, 0, size, size), new Vector2(0.5f, 0.5f), 100f, 0, SpriteMeshType.FullRect, border);
		}

		// ------------------------------------------------------------------
		// Builders
		// ------------------------------------------------------------------

		public static RectTransform Rect(string name, Transform parent)
		{
			var go = new GameObject(name, typeof(RectTransform));
			go.layer = 5; // UI
			var rt = (RectTransform)go.transform;
			rt.SetParent(parent, false);
			return rt;
		}

		public static RectTransform Place(this RectTransform rt, Vector2 anchor, Vector2 pivot, Vector2 pos, Vector2 size)
		{
			rt.anchorMin = anchor;
			rt.anchorMax = anchor;
			rt.pivot = pivot;
			rt.anchoredPosition = pos;
			rt.sizeDelta = size;
			return rt;
		}

		public static RectTransform Stretch(this RectTransform rt, float left = 0, float right = 0, float top = 0, float bottom = 0)
		{
			rt.anchorMin = Vector2.zero;
			rt.anchorMax = Vector2.one;
			rt.pivot = new Vector2(0.5f, 0.5f);
			rt.offsetMin = new Vector2(left, bottom);
			rt.offsetMax = new Vector2(-right, -top);
			return rt;
		}

		public static Image AddImage(RectTransform rt, Color color, Sprite sprite = null, float cornerScale = 1f, bool raycast = true)
		{
			var img = rt.gameObject.AddComponent<Image>();
			img.sprite = sprite != null ? sprite : Rounded;
			img.type = img.sprite == Circle ? Image.Type.Simple : Image.Type.Sliced;
			img.pixelsPerUnitMultiplier = cornerScale;
			img.color = color;
			img.raycastTarget = raycast;
			return img;
		}

		public static Image Panel(string name, Transform parent, Color color, float cornerScale = 1f)
		{
			var rt = Rect(name, parent);
			return AddImage(rt, color, Rounded, cornerScale);
		}

		public static TextMeshProUGUI Text(Transform parent, string name, string text, float size, Color color,
			TextAlignmentOptions align = TextAlignmentOptions.Left, bool header = false)
		{
			var rt = Rect(name, parent);
			rt.Stretch();
			var tmp = rt.gameObject.AddComponent<TextMeshProUGUI>();
			tmp.font = header ? HeaderFont : BodyFont;
			tmp.text = text;
			tmp.fontSize = size;
			tmp.color = color;
			tmp.alignment = align;
			tmp.raycastTarget = false;
			tmp.textWrappingMode = TextWrappingModes.NoWrap;
			tmp.overflowMode = TextOverflowModes.Overflow;
			if (!header) tmp.fontStyle = FontStyles.Bold;
			return tmp;
		}

		public static Button MakeButton(Transform parent, string name, string text, float fontSize, Color color,
			out Image background, out TextMeshProUGUI label, bool header = false)
		{
			var rt = Rect(name, parent);
			background = AddImage(rt, color, Rounded, 1.7f);
			var btn = rt.gameObject.AddComponent<Button>();
			btn.targetGraphic = background;
			var colors = btn.colors;
			colors.normalColor = Color.white;
			colors.highlightedColor = new Color(0.86f, 0.92f, 1f, 1f);
			colors.selectedColor = Color.white;
			colors.pressedColor = new Color(0.7f, 0.7f, 0.75f, 1f);
			colors.disabledColor = new Color(0.55f, 0.55f, 0.6f, 0.55f);
			colors.fadeDuration = 0.08f;
			btn.colors = colors;
			btn.navigation = new Navigation { mode = Navigation.Mode.None };
			label = Text(rt, "Label", text, fontSize, TextMain, TextAlignmentOptions.Center, header);
			return btn;
		}

		public static HorizontalLayoutGroup Row(RectTransform rt, float spacing, int padding = 0)
		{
			var h = rt.gameObject.AddComponent<HorizontalLayoutGroup>();
			h.spacing = spacing;
			h.padding = new RectOffset(padding, padding, padding, padding);
			h.childControlWidth = true;
			h.childControlHeight = true;
			h.childForceExpandWidth = true;
			h.childForceExpandHeight = true;
			h.childAlignment = TextAnchor.MiddleCenter;
			return h;
		}

		public static VerticalLayoutGroup Column(RectTransform rt, float spacing, int padding = 0)
		{
			var v = rt.gameObject.AddComponent<VerticalLayoutGroup>();
			v.spacing = spacing;
			v.padding = new RectOffset(padding, padding, padding, padding);
			v.childControlWidth = true;
			v.childControlHeight = true;
			v.childForceExpandWidth = true;
			v.childForceExpandHeight = false;
			v.childAlignment = TextAnchor.UpperCenter;
			return v;
		}

		public static string Hex(Color c)
		{
			return ColorUtility.ToHtmlStringRGB(c);
		}
	}
}
