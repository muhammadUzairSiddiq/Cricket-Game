using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Broadcast-quality look for the ground, driven by <see cref="MatchConditions"/>:
	/// - Sky panorama, sun direction/colour/intensity, soft ambient and clean, light atmospheric haze per
	///   weather (sunny / sun &amp; cloud / overcast)
	/// - A high-detail pitch strip (creases, wear, footmarks, real crack network) per pitch type
	/// - Striped, blade-detailed outfield
	/// - A post-processing grade (ACES, gentle bloom, contrast, white balance, vignette) and SMAA on every camera
	/// Textures/materials come from Assets/Resources/CricketEnv (Cricket Game / Environment / Bake).
	/// </summary>
	[DefaultExecutionOrder(-40)]
	public class EnvironmentDirector : MonoBehaviour
	{
		public static EnvironmentDirector Instance { get; private set; }

		private const string Res = "CricketEnv/";
		private const float StripWidth = 3.9f, StripLength = 26.2f;

		private Light sun;
		private Volume volume;
		private VolumeProfile profile;
		private ColorAdjustments colorAdj;
		private WhiteBalance whiteBalance;
		private Bloom bloom;
		private Vignette vignette;
		private Tonemapping tonemap;
		private ShadowsMidtonesHighlights smh;

		private MeshRenderer pitchRenderer;
		private MeshRenderer outfieldRenderer;
		private float nextCameraSweep;
		private bool built;

		private void Awake()
		{
			Instance = this;
			MatchConditions.Load();
		}

		private void OnEnable() { MatchConditions.Changed += Apply; }
		private void OnDisable() { MatchConditions.Changed -= Apply; }

		private void OnDestroy()
		{
			if (Instance == this) Instance = null;
			if (profile != null) Destroy(profile);
		}

		private void Start()
		{
			Build();
			Apply();
		}

		private void LateUpdate()
		{
			if (Time.unscaledTime >= nextCameraSweep)
			{
				nextCameraSweep = Time.unscaledTime + 1f;
				ConfigureCameras();
			}
		}

		// =====================================================================
		// Build
		// =====================================================================

		private void Build()
		{
			if (built) return;
			built = true;

			sun = RenderSettings.sun;
			if (sun == null)
			{
				foreach (var l in FindObjectsByType<Light>())
					if (l.type == LightType.Directional) { sun = l; break; }
			}

			BuildVolume();
			if (StadiumDirector.Instance != null) { HideOldGround(); return; }
			BuildPitch();
			BuildOutfield();
		}

		private void BuildVolume()
		{
			var go = new GameObject("[Environment Grade Volume]");
			go.transform.SetParent(transform, false);
			volume = go.AddComponent<Volume>();
			volume.isGlobal = true;
			volume.priority = 100f;
			profile = ScriptableObject.CreateInstance<VolumeProfile>();
			profile.name = "Environment Grade (runtime)";

			tonemap = profile.Add<Tonemapping>(true);
			tonemap.mode.Override(TonemappingMode.ACES);

			bloom = profile.Add<Bloom>(true);
			bloom.threshold.Override(1.05f);
			bloom.intensity.Override(0.35f);
			bloom.scatter.Override(0.62f);
			bloom.highQualityFiltering.Override(true);
			bloom.clamp.Override(10f); // one runaway pixel must never white out the whole screen

			colorAdj = profile.Add<ColorAdjustments>(true);
			colorAdj.contrast.Override(14f);
			colorAdj.saturation.Override(10f);
			colorAdj.postExposure.Override(0.2f);

			whiteBalance = profile.Add<WhiteBalance>(true);
			smh = profile.Add<ShadowsMidtonesHighlights>(true);

			vignette = profile.Add<Vignette>(true);
			vignette.intensity.Override(0.17f);
			vignette.smoothness.Override(0.45f);

			volume.sharedProfile = profile;
		}

		/// <summary>The new stadium brings its own pitch and grass; the old ones stay only as colliders.</summary>
		private static void HideOldGround()
		{
			foreach (string n in new[] { "Pitch", "Ground" })
			{
				GameObject go = GameObject.Find("MODELS/" + n);
				if (go != null && go.TryGetComponent<Renderer>(out var r)) r.enabled = false;
			}
		}

		private void BuildPitch()
		{
			var session = BowlingSession.Instance;
			PitchGeometry g = session != null ? session.Pitch : null;
			GameObject oldPitch = GameObject.Find("MODELS/Pitch") ?? GameObject.Find("Pitch");
			if (g == null || !g.IsValid || oldPitch == null) return;

			var oldRend = oldPitch.GetComponent<Renderer>();
			float top = oldRend != null ? oldRend.bounds.max.y : g.GroundY;

			var go = new GameObject("Pitch Surface (HD)");
			go.transform.SetParent(transform, false);
			go.transform.SetPositionAndRotation(new Vector3(g.Middle.x, top + 0.004f, g.Middle.z), Quaternion.LookRotation(g.Forward, Vector3.up));
			// Mesh covers the 3.05 m strip plus a little grass; the baked map spans StripWidth
			const float meshWidth = 3.3f;
			float du = (StripWidth - meshWidth) * 0.5f / StripWidth;
			go.AddComponent<MeshFilter>().sharedMesh = Quad(meshWidth, StripLength, 6, 40, new Vector2(du, 0f), new Vector2(1f - du, 1f));
			pitchRenderer = go.AddComponent<MeshRenderer>();
			pitchRenderer.shadowCastingMode = ShadowCastingMode.Off;
			pitchRenderer.receiveShadows = true;
			if (oldRend != null) oldRend.enabled = false; // keep its collider for the bounce
		}

		private void BuildOutfield()
		{
			var session = BowlingSession.Instance;
			PitchGeometry g = session != null ? session.Pitch : null;
			GameObject ground = GameObject.Find("MODELS/Ground") ?? GameObject.Find("Ground");
			var mat = Resources.Load<Material>(Res + "Outfield");
			if (g == null || !g.IsValid || ground == null || mat == null) return;
			var rend = ground.GetComponent<Renderer>();
			if (rend == null) return;

			// 160 x 160 m sheet centred on the pitch middle so grass reaches past the stadium boundary rope
			var go = new GameObject("Outfield (HD)");
			go.transform.SetParent(transform, false);
			go.transform.position = new Vector3(g.Middle.x, rend.bounds.max.y + 0.002f, g.Middle.z);
			go.AddComponent<MeshFilter>().sharedMesh = Quad(160f, 160f, 48, 48, Vector2.zero, Vector2.one);
			outfieldRenderer = go.AddComponent<MeshRenderer>();
			var inst = new Material(mat);
			outfieldRenderer.sharedMaterial = inst;
			outfieldRenderer.shadowCastingMode = ShadowCastingMode.Off;
			rend.enabled = false;
		}

		/// <summary>Flat grid in the XZ plane (x across, z along), UVs mapped from uv0 to uv1.</summary>
		private static Mesh Quad(float width, float length, int nx, int nz, Vector2 uv0, Vector2 uv1)
		{
			var m = new Mesh { name = "Quad Grid" };
			var verts = new Vector3[(nx + 1) * (nz + 1)];
			var uvs = new Vector2[verts.Length];
			var norms = new Vector3[verts.Length];
			for (int j = 0; j <= nz; j++)
			for (int i = 0; i <= nx; i++)
			{
				float u = (float)i / nx, v = (float)j / nz;
				int k = j * (nx + 1) + i;
				verts[k] = new Vector3((u - 0.5f) * width, 0f, (v - 0.5f) * length);
				uvs[k] = new Vector2(Mathf.Lerp(uv0.x, uv1.x, u), Mathf.Lerp(uv0.y, uv1.y, v));
				norms[k] = Vector3.up;
			}
			var tris = new int[nx * nz * 6];
			int t = 0;
			for (int j = 0; j < nz; j++)
			for (int i = 0; i < nx; i++)
			{
				int a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
				tris[t++] = a; tris[t++] = c; tris[t++] = b;
				tris[t++] = b; tris[t++] = c; tris[t++] = d;
			}
			m.vertices = verts;
			m.uv = uvs;
			m.normals = norms;
			m.triangles = tris;
			m.RecalculateTangents();
			m.RecalculateBounds();
			return m;
		}

		// =====================================================================
		// Apply conditions
		// =====================================================================

		public void Apply()
		{
			if (!built) return;
			ApplyPitch();
			ApplyWeather();
		}

		private void ApplyPitch()
		{
			if (StadiumDirector.Instance != null) { StadiumDirector.Instance.ApplyPitch(MatchConditions.Pitch); return; }
			if (pitchRenderer == null) return;
			var mat = Resources.Load<Material>(Res + "Pitch_" + MatchConditions.Pitch);
			if (mat != null) pitchRenderer.sharedMaterial = mat;
		}

		private struct WeatherLook
		{
			public string Sky;
			public float Elevation, SunIntensity, ShadowStrength, Fog, Exposure, Temperature, Tint, Saturation, Contrast;
			public Color SunColor, AmbSky, AmbEquator, AmbGround, FogColor;
		}

		private static WeatherLook Look(WeatherType w)
		{
			switch (w)
			{
				case WeatherType.Sunny:
					return new WeatherLook { Sky = "Sky_Sunny", Elevation = 50f, SunIntensity = 2.35f, ShadowStrength = 0.88f,
						SunColor = new Color(1f, 0.96f, 0.89f), AmbSky = new Color(0.50f, 0.64f, 0.88f), AmbEquator = new Color(0.52f, 0.58f, 0.60f),
						AmbGround = new Color(0.26f, 0.30f, 0.20f), Fog = 0.0011f, FogColor = new Color(0.70f, 0.80f, 0.92f),
						Exposure = 0.22f, Temperature = 4f, Tint = 0f, Saturation = 12f, Contrast = 6f };
				case WeatherType.Overcast:
					return new WeatherLook { Sky = "Sky_Overcast", Elevation = 55f, SunIntensity = 0.95f, ShadowStrength = 0.32f,
						SunColor = new Color(0.88f, 0.91f, 0.97f), AmbSky = new Color(0.78f, 0.80f, 0.84f), AmbEquator = new Color(0.62f, 0.64f, 0.66f),
						AmbGround = new Color(0.30f, 0.32f, 0.28f), Fog = 0.0032f, FogColor = new Color(0.76f, 0.78f, 0.80f),
						Exposure = 0.35f, Temperature = -6f, Tint = 0f, Saturation = 2f, Contrast = 10f };
				default:
					return new WeatherLook { Sky = "Sky_SunnyCloudy", Elevation = 42f, SunIntensity = 2.1f, ShadowStrength = 0.82f,
						SunColor = new Color(1f, 0.95f, 0.87f), AmbSky = new Color(0.52f, 0.64f, 0.84f), AmbEquator = new Color(0.55f, 0.60f, 0.62f),
						AmbGround = new Color(0.27f, 0.30f, 0.21f), Fog = 0.0015f, FogColor = new Color(0.72f, 0.82f, 0.92f),
						Exposure = 0.26f, Temperature = 2f, Tint = 0f, Saturation = 10f, Contrast = 6f };
			}
		}

		/// <summary>Sun elevation measured from the HDRI sky by the baker (Resources/CricketEnv/SkySun.txt), or -1.</summary>
		private static float HdriSunElevation(string skyName)
		{
			var txt = Resources.Load<TextAsset>(Res + "SkySun");
			if (txt == null) return -1f;
			foreach (string line in txt.text.Split('\n'))
			{
				string[] p = line.Trim().Split(' ');
				if (p.Length == 2 && p[0] == skyName && float.TryParse(p[1], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float e))
					return e;
			}
			return -1f;
		}

		/// <summary>Must match EnvironmentBaker.SunDirection (sun position painted in the sky panorama).</summary>
		private static Vector3 SunDirection(float elevation)
		{
			float e = elevation * Mathf.Deg2Rad, a = -35f * Mathf.Deg2Rad; // keep in step with EnvironmentBaker.SunAzimuth
			return new Vector3(Mathf.Cos(e) * Mathf.Cos(a), Mathf.Sin(e), Mathf.Cos(e) * Mathf.Sin(a)).normalized;
		}

		private void ApplyWeather()
		{
			if (StadiumDirector.Instance != null)
			{
				float exposure = StadiumDirector.Instance.ApplyLight(sun, MatchConditions.Weather);
				tonemap.mode.Override(TonemappingMode.Neutral);
				colorAdj.postExposure.Override(exposure);
				// afternoon light: strong shadows, warm but not loud colours
				bool day = !StadiumDirector.Instance.IsNight;
				colorAdj.saturation.Override(day ? -7f : 2f);
				colorAdj.contrast.Override(day ? 15f : 7f);
				whiteBalance.temperature.Override(day ? 5f : 0f);
				whiteBalance.tint.Override(0f);
				bloom.intensity.Override(StadiumDirector.Instance.IsNight ? 0.45f : 0.2f);
				return;
			}
			WeatherLook L = Look(MatchConditions.Weather);
			float hdriElev = HdriSunElevation(L.Sky.Substring(4));
			if (hdriElev > 0f) L.Elevation = hdriElev; // match the sun disc in the photographed sky

			var sky = Resources.Load<Material>(Res + L.Sky);
			if (sky != null) RenderSettings.skybox = sky;

			if (sun != null)
			{
				sun.transform.rotation = Quaternion.LookRotation(-SunDirection(L.Elevation), Vector3.up);
				sun.color = L.SunColor;
				sun.useColorTemperature = false;
				sun.intensity = L.SunIntensity;
				sun.shadows = LightShadows.Soft;
				sun.shadowStrength = L.ShadowStrength;
				sun.shadowBias = 0.04f;
				sun.shadowNormalBias = 0.3f;
				RenderSettings.sun = sun;
			}

			RenderSettings.ambientMode = AmbientMode.Trilight;
			RenderSettings.ambientSkyColor = L.AmbSky;
			RenderSettings.ambientEquatorColor = L.AmbEquator;
			RenderSettings.ambientGroundColor = L.AmbGround;
			RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
			RenderSettings.reflectionIntensity = 0.8f;

			RenderSettings.fog = true;
			RenderSettings.fogMode = FogMode.ExponentialSquared;
			RenderSettings.fogDensity = L.Fog;
			RenderSettings.fogColor = L.FogColor;

			if (colorAdj != null)
			{
				colorAdj.postExposure.Override(L.Exposure);
				colorAdj.saturation.Override(L.Saturation);
				colorAdj.contrast.Override(L.Contrast);
				whiteBalance.temperature.Override(L.Temperature);
				whiteBalance.tint.Override(L.Tint);
				bloom.intensity.Override(MatchConditions.Weather == WeatherType.Overcast ? 0.2f : 0.35f);
				// Slightly cool shadows, warm highlights: the sunlit-ground broadcast look
				smh.shadows.Override(new Vector4(0.96f, 0.98f, 1.04f, 0f));
				smh.highlights.Override(new Vector4(1.03f, 1.01f, 0.97f, 0f));
			}

			DynamicGI.UpdateEnvironment();
		}

		// =====================================================================
		// Cameras
		// =====================================================================

		private static void ConfigureCameras()
		{
			foreach (var cam in Camera.allCameras)
			{
				if (cam == null || cam.cameraType != CameraType.Game) continue;
				var data = cam.GetUniversalAdditionalCameraData();
				if (data == null) continue;
				if (cam.targetTexture != null) continue; // portrait renders etc.
				data.renderPostProcessing = true;
				if (data.antialiasing == AntialiasingMode.None)
				{
					data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
					data.antialiasingQuality = AntialiasingQuality.High;
				}
				if (cam.farClipPlane < 1500f) cam.farClipPlane = 1500f;
			}
		}
	}
}
