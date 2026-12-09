using System.Collections.Generic;
using CricketGame.Gameplay;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace CricketGame.UI
{
	/// <summary>
	/// HUD panel to pick the match conditions: pitch surface (standard / green top / dry turner / flat road)
	/// and weather (sunny / sun & cloud / overcast). Changes apply instantly between deliveries.
	/// Keys: [G] cycles the pitch, [W] cycles the weather.
	/// </summary>
	public class ConditionsPanelUI
	{
		private readonly List<(PitchType type, Image bg, TextMeshProUGUI label)> pitchButtons = new List<(PitchType, Image, TextMeshProUGUI)>();
		private readonly List<(WeatherType type, Image bg, TextMeshProUGUI label)> weatherButtons = new List<(WeatherType, Image, TextMeshProUGUI)>();

		public ConditionsPanelUI(Transform parent, Vector2 topRightOffset)
		{
			var panel = HudStyle.Panel("Conditions Panel", parent, HudStyle.PanelBg).rectTransform;
			panel.Place(new Vector2(1, 1), new Vector2(1, 1), topRightOffset, new Vector2(520, 150));

			var caption = HudStyle.Text(panel, "Caption", "CONDITIONS  <color=#FFC933>[G] PITCH  [W] WEATHER</color>", 15, HudStyle.TextDim);
			caption.rectTransform.Place(new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -10), new Vector2(480, 22));
			caption.characterSpacing = 2f;

			var pitchRow = Row(panel, -38);
			foreach (PitchType p in System.Enum.GetValues(typeof(PitchType)))
			{
				PitchType pt = p;
				var btn = HudStyle.MakeButton(pitchRow, pt.ToString(), MatchConditions.PitchName(pt), 14, HudStyle.ButtonBg, out var bg, out var label);
				btn.onClick.AddListener(() => { Deselect(); MatchConditions.SetPitch(pt); });
				pitchButtons.Add((pt, bg, label));
			}

			var weatherRow = Row(panel, -92);
			foreach (WeatherType w in System.Enum.GetValues(typeof(WeatherType)))
			{
				WeatherType wt = w;
				var btn = HudStyle.MakeButton(weatherRow, wt.ToString(), MatchConditions.WeatherName(wt), 14, HudStyle.ButtonBg, out var bg, out var label);
				btn.onClick.AddListener(() => { Deselect(); MatchConditions.SetWeather(wt); });
				weatherButtons.Add((wt, bg, label));
			}

			MatchConditions.Changed += Refresh;
			Refresh();
		}

		public void Dispose()
		{
			MatchConditions.Changed -= Refresh;
		}

		public void HandleKeys()
		{
			if (Input.GetKeyDown(KeyCode.G))
				MatchConditions.SetPitch((PitchType)(((int)MatchConditions.Pitch + 1) % 4));
			if (Input.GetKeyDown(KeyCode.W))
				MatchConditions.SetWeather((WeatherType)(((int)MatchConditions.Weather + 1) % 3));
		}

		private static RectTransform Row(RectTransform panel, float y)
		{
			var row = HudStyle.Rect("Row", panel);
			row.Place(new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, y), new Vector2(496, 46));
			var h = HudStyle.Row(row, 8);
			h.childForceExpandWidth = true;
			h.childForceExpandHeight = true;
			h.childControlWidth = true;
			h.childControlHeight = true;
			return row;
		}

		private void Refresh()
		{
			foreach (var b in pitchButtons) Style(b.bg, b.label, b.type == MatchConditions.Pitch);
			foreach (var b in weatherButtons) Style(b.bg, b.label, b.type == MatchConditions.Weather);
		}

		private static void Style(Image bg, TextMeshProUGUI label, bool on)
		{
			if (bg != null) bg.color = on ? HudStyle.Gold : HudStyle.ButtonBg;
			if (label != null) label.color = on ? Color.black : HudStyle.TextMain;
		}

		private static void Deselect()
		{
			if (EventSystem.current != null) EventSystem.current.SetSelectedGameObject(null);
		}
	}
}
