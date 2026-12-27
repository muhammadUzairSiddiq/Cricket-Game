using System.Text;
using TMPro;
using UnityEngine;
using CricketGame.Match;
using CricketGame.Meta;
using CricketGame.UI;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// The real score on the stadium's big screens. A small picture is drawn only when the score changes and is
	/// shown by the screen material; before a match the screens keep their printed picture.
	/// </summary>
	public class StadiumScreen : MonoBehaviour
	{
		private static readonly int BaseMap = Shader.PropertyToID("_BaseMap");
		private RenderTexture picture;
		private Camera cam;
		private TextMeshPro title, score, lines, foot;
		private MatchManager match;
		private MaterialPropertyBlock block;
		private bool dirty;

		private void Update()
		{
			if (match == null)
			{
				match = MatchManager.Instance;
				if (match == null) return;
				match.ScoreChanged += Mark;
				match.PhaseChanged += Mark;
			}
			if (dirty) { dirty = false; Draw(); }
		}

		private void Mark() { dirty = true; }

		private void OnDestroy()
		{
			if (match != null) { match.ScoreChanged -= Mark; match.PhaseChanged -= Mark; }
			if (picture != null) picture.Release();
			if (cam != null) Destroy(cam.gameObject);
		}

		private void Draw()
		{
			var inn = match.Innings;
			if (inn == null || match.Now == MatchManager.Phase.Menu) { Show(null); return; }
			if (cam == null) Build();
			string bat = inn.PlayerBatting ? Teams.Mine.Name : match.Opponent.Name;
			title.text = bat.ToUpperInvariant();
			score.text = $"{inn.Runs}-{inn.Wickets}";
			var s = new StringBuilder();
			if (match.Striker != null) s.Append($"{match.Striker.Name}*   {match.Striker.Runs} ({match.Striker.Balls})\n");
			if (match.NonStriker != null) s.Append($"{match.NonStriker.Name}   {match.NonStriker.Runs} ({match.NonStriker.Balls})\n");
			lines.text = s.ToString();
			foot.text = $"OVERS {inn.Balls / 6}.{inn.Balls % 6}" + (inn.Target > 0 ? $"     TARGET {inn.Target}" : "");
			cam.gameObject.SetActive(true);
			cam.Render();
			cam.gameObject.SetActive(false);
			Show(picture);
		}

		private void Show(Texture t)
		{
			block = block ?? new MaterialPropertyBlock();
			foreach (var r in GetComponentsInChildren<Renderer>(true))
			{
				if (!r.name.StartsWith("Screens")) continue;
				if (t == null) { r.SetPropertyBlock(null); continue; }
				r.GetPropertyBlock(block);
				block.SetTexture(BaseMap, t);
				r.SetPropertyBlock(block);
			}
		}

		private void Build()
		{
			picture = new RenderTexture(1024, 576, 16, RenderTextureFormat.ARGB32) { name = "Stadium Screen", useMipMap = true, autoGenerateMips = true };
			cam = new GameObject("Stadium Screen Studio").AddComponent<Camera>();
			cam.enabled = false;
			cam.transform.position = new Vector3(0f, -600f, 0f); // far below the ground, like the portrait studio
			cam.orthographic = true; cam.orthographicSize = 2.88f;
			cam.nearClipPlane = 0.1f; cam.farClipPlane = 5f;
			cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(0.012f, 0.024f, 0.055f);
			cam.targetTexture = picture;
			var band = GameObject.CreatePrimitive(PrimitiveType.Quad);
			Destroy(band.GetComponent<Collider>());
			band.transform.SetParent(cam.transform, false);
			band.transform.localPosition = new Vector3(0f, 2.43f, 2f); band.transform.localScale = new Vector3(10.3f, 0.95f, 1f);
			var m = new Material(Shader.Find("Universal Render Pipeline/Unlit")); m.SetColor("_BaseColor", new Color(0.09f, 0.21f, 0.46f));
			band.GetComponent<Renderer>().sharedMaterial = m;
			title = Text("Title", 2.42f, 0.8f, 6f, Color.white, HudStyle.HeaderFont);
			score = Text("Score", 0.95f, 2.0f, 17f, new Color(1f, 0.90f, 0.55f), HudStyle.HeaderFont);
			lines = Text("Batters", -0.95f, 1.5f, 5.4f, Color.white, HudStyle.BodyFont);
			foot = Text("Overs", -2.35f, 0.8f, 5f, new Color(0.62f, 0.75f, 0.97f), HudStyle.BodyFont);
		}

		private TextMeshPro Text(string name, float y, float height, float size, Color c, TMP_FontAsset font)
		{
			var t = new GameObject(name).AddComponent<TextMeshPro>();
			t.transform.SetParent(cam.transform, false);
			t.transform.localPosition = new Vector3(0f, y, 1.5f);
			t.rectTransform.sizeDelta = new Vector2(9.8f, height);
			t.font = font; t.color = c; t.alignment = TextAlignmentOptions.Center;
			t.enableAutoSizing = true; t.fontSizeMin = 2f; t.fontSizeMax = size;
			t.textWrappingMode = TextWrappingModes.NoWrap;
			return t;
		}
	}
}
