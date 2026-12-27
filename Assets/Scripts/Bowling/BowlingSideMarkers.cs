using System.Collections.Generic;
using TMPro;
using UnityEngine;
using CricketGame.UI;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Clickable markers on the pitch for choosing the bowling side.
	/// - Crease markers: where the bowler delivers (over / around the wicket)
	/// - Run-up markers: where the bowler starts his run-up (long for pace, short for spin)
	/// Pace and spin bowlers get their own colour-coded points (from the spawn mappings).
	/// Only the current bowler's category is shown; the active side glows, the other is dimmed.
	/// </summary>
	public class BowlingSideMarkers : MonoBehaviour
	{
		public static readonly Color PaceColor = new Color(1f, 0.45f, 0.18f);
		public static readonly Color SpinColor = new Color(0.2f, 0.85f, 0.95f);

		[SerializeField] private float creaseMarkerRadius = 0.42f;   // metres
		[SerializeField] private float runUpMarkerRadius = 0.55f;    // metres
		[SerializeField] private float creaseDistance = 1.0f;        // metres in front of the stumps
		[SerializeField] private float clickRadius = 0.75f;          // metres

		private class Marker
		{
			public GameObject Root;
			public Transform Disc;
			public Material Material;
			public TextMeshPro Label;
			public BowlerSpawnMapping Mapping;
			public bool IsSpawn01;
			public BowlerCategory Category;
			public bool IsCrease;
			public Vector3 Position;
			public float Radius;
			public bool Hovered;
		}

		private readonly List<Marker> markers = new List<Marker>();
		private BowlingSession session;
		private Transform root;
		private static Texture2D ringTexture;
		private Camera cachedCam;
		private float camRefreshTime;
		private bool built;

		private void Start()
		{
			session = BowlingSession.Instance;
		}

		private void Build()
		{
			built = true;
			if (session == null || session.Controller == null || session.Pitch == null) return;

			root = new GameObject("Bowling Side Markers").transform;
			PitchGeometry p = session.Pitch;
			var mappings = session.Controller.bowlerSpawnMappings;
			if (mappings == null) return;

			var seenPairs = new HashSet<(EntityId, EntityId)>();
			foreach (var mapping in mappings)
			{
				if (mapping == null || mapping.spawn01 == null || mapping.spawn02 == null || mapping.bowlerPrefab == null) continue;
				var key = (mapping.spawn01.GetEntityId(), mapping.spawn02.GetEntityId());
				if (!seenPairs.Add(key)) continue;

				BowlerInfo info = BowlingSession.Describe(mapping.bowlerPrefab);
				CreatePair(mapping, info, p, true);
				CreatePair(mapping, info, p, false);
			}
		}

		private void CreatePair(BowlerSpawnMapping mapping, BowlerInfo info, PitchGeometry p, bool crease)
		{
			float u = p.Unit;
			float lat01 = p.Lateral(mapping.spawn01.position);
			float lat02 = p.Lateral(mapping.spawn02.position);
			bool spawn01IsLeft = lat01 < lat02;

			for (int i = 0; i < 2; i++)
			{
				bool isSpawn01 = i == 0;
				Transform spawn = isSpawn01 ? mapping.spawn01 : mapping.spawn02;
				bool isLeft = isSpawn01 ? spawn01IsLeft : !spawn01IsLeft;

				Vector3 pos;
				float radius;
				if (crease)
				{
					// Delivery stride position: just in front of the stumps, wide of them on that side
					float lateral = Mathf.Clamp(Mathf.Abs(p.Lateral(spawn.position)), 0.55f * u, 1.25f * u) * (isLeft ? -1f : 1f);
					pos = p.BowlerEnd + p.Forward * (creaseDistance * u) + p.Right * lateral;
					radius = creaseMarkerRadius * u;
				}
				else
				{
					pos = spawn.position;
					radius = runUpMarkerRadius * u;
				}
				pos.y = p.GroundY + 0.015f * u;

				var m = new Marker
				{
					Mapping = mapping,
					IsSpawn01 = isSpawn01,
					Category = info.Category,
					IsCrease = crease,
					Position = pos,
					Radius = radius
				};
				BuildVisual(m, info, p);
				markers.Add(m);
			}
		}

		private void BuildVisual(Marker m, BowlerInfo info, PitchGeometry p)
		{
			string catName = m.Category == BowlerCategory.Spin ? "SPIN" : "PACE";
			m.Root = new GameObject($"{catName} {(m.IsCrease ? "Crease" : "Run-up")} Marker {(m.IsSpawn01 ? "01" : "02")}");
			m.Root.transform.SetParent(root, false);
			m.Root.transform.position = m.Position;
			m.Root.layer = 2; // Ignore Raycast

			GameObject disc = GameObject.CreatePrimitive(PrimitiveType.Quad);
			DestroyImmediate(disc.GetComponent<Collider>()); // never block bowler triggers or target raycasts
			disc.name = "Disc";
			disc.layer = 2;
			disc.transform.SetParent(m.Root.transform, false);
			disc.transform.localRotation = Quaternion.LookRotation(Vector3.down, p.Forward);
			disc.transform.localScale = Vector3.one * (m.Radius * 2f);
			var mr = disc.GetComponent<MeshRenderer>();
			mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
			mr.receiveShadows = false;
			m.Material = new Material(Shader.Find("Sprites/Default"));
			m.Material.mainTexture = GetRingTexture();
			m.Material.renderQueue = 3100;
			mr.sharedMaterial = m.Material;
			m.Disc = disc.transform;

			var labelGo = new GameObject("Label");
			labelGo.layer = 2;
			labelGo.transform.SetParent(m.Root.transform, false);
			labelGo.transform.localPosition = Vector3.up * (0.5f * p.Unit);
			m.Label = labelGo.AddComponent<TextMeshPro>();
			m.Label.alignment = TextAlignmentOptions.Center;
			m.Label.fontSize = 2.2f;
			m.Label.fontStyle = FontStyles.Bold;
			m.Label.textWrappingMode = TextWrappingModes.NoWrap;
			m.Label.outlineWidth = 0.25f;
			m.Label.outlineColor = new Color32(0, 0, 0, 200);
			m.Label.rectTransform.sizeDelta = new Vector2(8f, 2f);
			labelGo.transform.localScale = Vector3.one * (0.22f * p.Unit);
			var font = HudStyle.HeaderFont;
			if (font != null) m.Label.font = font;
			m.Label.GetComponent<MeshRenderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

			m.Root.SetActive(false);
		}

		private void LateUpdate()
		{
			if (session == null)
			{
				session = BowlingSession.Instance;
				if (session == null) return;
			}
			if (!built)
			{
				if (session.CurrentBowler == null) return; // wait until the scene is set up
				Build();
			}
			if (markers.Count == 0) return;

			string state = session.State;
			bool showState = state == "PitchCam" || state == "CameraFollow" || state == "Failed";
			BowlerSpawnMapping current = session.Controller.GetCurrentSpawnMapping();
			bool onSpawn01 = current == null || current.useSpawn01;
			bool leftArm = session.CurrentInfo.LeftArm;
			Camera cam = ActiveCamera();
			bool canChange = session.CanChangeSetup;

			Marker hovered = null;
			if (showState && canChange && cam != null && !session.InputBlocked && !BowlingHUD.IsScreenPointOverHud(Input.mousePosition))
			{
				hovered = PickMarker(cam, Input.mousePosition, current);
				if (hovered != null && Input.GetMouseButtonDown(0))
				{
					session.SetSide(hovered.IsSpawn01);
					onSpawn01 = hovered.IsSpawn01;
				}
			}

			float pulse = 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 4f);
			for (int i = 0; i < markers.Count; i++)
			{
				Marker m = markers[i];
				bool visible = showState && current != null && SamePair(m.Mapping, current);
				if (m.Root.activeSelf != visible) m.Root.SetActive(visible);
				if (!visible) continue;

				bool active = m.IsSpawn01 == onSpawn01;
				bool isHover = m == hovered;
				Color baseColor = m.Category == BowlerCategory.Spin ? SpinColor : PaceColor;
				float alpha = active ? 0.75f + 0.25f * pulse : (isHover ? 0.7f : 0.32f);
				Color c = active ? baseColor : Color.Lerp(baseColor, Color.white, 0.35f);
				c.a = alpha;
				m.Material.color = c;

				float scale = (active ? 1f + 0.06f * pulse : 0.9f) * (isHover ? 1.12f : 1f);
				m.Disc.localScale = Vector3.one * (m.Radius * 2f * scale);

				bool over = session.IsOverTheWicket(m.Mapping, m.IsSpawn01, leftArm);
				string cat = m.Category == BowlerCategory.Spin ? "SPIN" : "PACE";
				string side = over ? "OVER" : "AROUND";
				string text = m.IsCrease ? $"{side}\n<size=60%>{cat}</size>" : $"<size=70%>RUN-UP</size>\n{side}";
				if (m.Label.text != text) m.Label.text = text;
				Color lc = active ? Color.white : new Color(1f, 1f, 1f, 0.55f);
				m.Label.color = lc;

				if (cam != null)
				{
					Vector3 toCam = m.Label.transform.position - cam.transform.position;
					if (toCam.sqrMagnitude > 0.0001f)
					{
						m.Label.transform.rotation = Quaternion.LookRotation(toCam.normalized, Vector3.up);
					}
				}
			}
		}

		private Marker PickMarker(Camera cam, Vector3 screenPos, BowlerSpawnMapping current)
		{
			if (current == null) return null;
			Ray ray = cam.ScreenPointToRay(screenPos);
			Plane ground = new Plane(Vector3.up, new Vector3(0f, session.Pitch.GroundY, 0f));
			if (!ground.Raycast(ray, out float dist)) return null;
			Vector3 hit = ray.GetPoint(dist);

			Marker best = null;
			float bestD = float.MaxValue;
			float u = session.Pitch.Unit;
			foreach (var m in markers)
			{
				if (!SamePair(m.Mapping, current)) continue;
				float d = PitchGeometry.FlatDistance(hit, m.Position);
				float limit = Mathf.Max(m.Radius, clickRadius * u);
				if (d < limit && d < bestD)
				{
					bestD = d;
					best = m;
				}
			}
			return best;
		}

		private static bool SamePair(BowlerSpawnMapping a, BowlerSpawnMapping b)
		{
			if (a == null || b == null) return false;
			return a == b || (a.spawn01 == b.spawn01 && a.spawn02 == b.spawn02);
		}

		private Camera ActiveCamera()
		{
			if (cachedCam != null && cachedCam.isActiveAndEnabled && Time.unscaledTime < camRefreshTime) return cachedCam;
			camRefreshTime = Time.unscaledTime + 0.25f;
			cachedCam = null;
			float bestDepth = float.MinValue;
			foreach (var c in Camera.allCameras)
			{
				if (c.targetTexture != null) continue;
				if (c.depth > bestDepth)
				{
					bestDepth = c.depth;
					cachedCam = c;
				}
			}
			return cachedCam;
		}

		private static Texture2D GetRingTexture()
		{
			if (ringTexture != null) return ringTexture;
			const int size = 128;
			ringTexture = new Texture2D(size, size, TextureFormat.RGBA32, false)
			{
				name = "MarkerRing",
				wrapMode = TextureWrapMode.Clamp,
				filterMode = FilterMode.Bilinear
			};
			var px = new Color32[size * size];
			float c = (size - 1) * 0.5f;
			for (int y = 0; y < size; y++)
			{
				for (int x = 0; x < size; x++)
				{
					float r = Mathf.Sqrt((x - c) * (x - c) + (y - c) * (y - c)) / c; // 0..1
					float a = 0f;
					// outer ring
					a = Mathf.Max(a, Smooth(r, 0.80f, 0.96f, 0.03f));
					// inner fill
					if (r < 0.80f) a = Mathf.Max(a, 0.22f);
					// centre dot
					a = Mathf.Max(a, Smooth(r, -1f, 0.18f, 0.04f));
					px[y * size + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(a) * 255));
				}
			}
			ringTexture.SetPixels32(px);
			ringTexture.Apply(false, true);
			return ringTexture;
		}

		private static float Smooth(float r, float inner, float outer, float feather)
		{
			float a = Mathf.InverseLerp(inner - feather, inner, r);
			float b = 1f - Mathf.InverseLerp(outer, outer + feather, r);
			return Mathf.Clamp01(Mathf.Min(a, b));
		}

		private void OnDestroy()
		{
			foreach (var m in markers)
			{
				if (m.Material != null) Destroy(m.Material);
			}
			if (root != null) Destroy(root.gameObject);
		}
	}
}
