using System.IO;
using UnityEditor;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Bakes the procedural environment textures and materials into Assets/Resources/CricketEnv:
	/// - Pitch surfaces (standard / green top / dry turner / flat road): a macro map of the whole strip with
	///   creases, wear, footmarks and roller lines, plus a tiling detail albedo + normal with real crack
	///   networks (Voronoi cracks, domain-warped) and soil grain.
	/// - Outfield: mowing stripes + tiling grass-blade detail.
	/// - Sky panoramas for three weathers (sunny, sun & cloud, overcast) with shaded cumulus clouds.
	/// Run from: Cricket Game / Environment / Bake Environment Textures.
	/// </summary>
	public static class EnvironmentBaker
	{
		public const string Folder = "Assets/Resources/CricketEnv";

		// Pitch strip size the macro map covers (metres): across x along
		public const float StripWidth = 3.9f;
		public const float StripLength = 26.2f;
		public const float DetailTile = 1.6f;     // metres per pitch detail tile
		public const float GrassTile = 0.9f;      // metres per grass detail tile

		private static readonly string[] PitchNames = { "Standard", "Green", "Dusty", "Flat" };
		private static readonly string[] SkyNames = { "Sunny", "SunnyCloudy", "Overcast" };

		[MenuItem("Cricket Game/Environment/Bake Environment Textures")]
		public static void BakeAll()
		{
			Directory.CreateDirectory(Folder);
			try
			{
				for (int i = 0; i < PitchNames.Length; i++)
				{
					EditorUtility.DisplayProgressBar("Baking environment", "Pitch " + PitchNames[i], i / 10f);
					BakePitch(i);
				}
				BakeDetailMask();
				EditorUtility.DisplayProgressBar("Baking environment", "Outfield", 0.45f);
				BakeGrass();
				for (int i = 0; i < SkyNames.Length; i++)
				{
					EditorUtility.DisplayProgressBar("Baking environment", "Sky " + SkyNames[i], 0.5f + i * 0.15f);
					if (!File.Exists($"{HdriFolder}/{SkyHdri[i]}")) BakeSky(i);
				}
				AssetDatabase.Refresh();
				ConfigureImporters();
				AssetDatabase.Refresh();
				CreateMaterials();
				AssetDatabase.SaveAssets();
				Debug.Log("[EnvironmentBaker] Environment textures and materials baked to " + Folder);
			}
			finally
			{
				EditorUtility.ClearProgressBar();
			}
		}

		// =====================================================================
		// Noise
		// =====================================================================

		private static float Hash(int x, int y, int seed)
		{
			unchecked
			{
				uint h = (uint)(x * 374761393 + y * 668265263 + seed * 144665);
				h = (h ^ (h >> 13)) * 1274126177u;
				h ^= h >> 16;
				return (h & 0xFFFFFF) / 16777215f;
			}
		}

		private static float Smooth(float t) => t * t * (3f - 2f * t);

		/// <summary>Value noise, periodic with period p (cells) when p > 0.</summary>
		private static float VNoise(float x, float y, int seed, int p = 0)
		{
			int xi = Mathf.FloorToInt(x), yi = Mathf.FloorToInt(y);
			float fx = Smooth(x - xi), fy = Smooth(y - yi);
			int x0 = xi, x1 = xi + 1, y0 = yi, y1 = yi + 1;
			if (p > 0) { x0 = Mod(x0, p); x1 = Mod(x1, p); y0 = Mod(y0, p); y1 = Mod(y1, p); }
			float a = Hash(x0, y0, seed), b = Hash(x1, y0, seed), c = Hash(x0, y1, seed), d = Hash(x1, y1, seed);
			return Mathf.Lerp(Mathf.Lerp(a, b, fx), Mathf.Lerp(c, d, fx), fy);
		}

		private static int Mod(int a, int p) { int r = a % p; return r < 0 ? r + p : r; }

		/// <summary>Fractal noise in [0,1]; periodic over 'period' base cells if period > 0.</summary>
		private static float Fbm(float x, float y, int octaves, int seed, int period = 0)
		{
			float sum = 0f, amp = 0.5f, norm = 0f;
			for (int o = 0; o < octaves; o++)
			{
				sum += VNoise(x, y, seed + o * 31, period) * amp;
				norm += amp;
				x *= 2f; y *= 2f;
				if (period > 0) period *= 2;
				amp *= 0.5f;
			}
			return sum / norm;
		}

		/// <summary>Periodic Voronoi edge distance (F2 - F1) in cell units, cells per tile = n.</summary>
		private static float VoronoiEdge(float x, float y, int n, int seed)
		{
			int xi = Mathf.FloorToInt(x), yi = Mathf.FloorToInt(y);
			float f1 = 9f, f2 = 9f;
			for (int j = -1; j <= 1; j++)
			for (int i = -1; i <= 1; i++)
			{
				int cx = xi + i, cy = yi + j;
				int hx = Mod(cx, n), hy = Mod(cy, n);
				float px = cx + 0.1f + 0.8f * Hash(hx, hy, seed);
				float py = cy + 0.1f + 0.8f * Hash(hx, hy, seed + 7);
				float dx = px - x, dy = py - y;
				float d = Mathf.Sqrt(dx * dx + dy * dy);
				if (d < f1) { f2 = f1; f1 = d; }
				else if (d < f2) f2 = d;
			}
			return f2 - f1;
		}

		// =====================================================================
		// Pitch
		// =====================================================================

		private struct PitchLook
		{
			public Color Soil, SoilDark, Grass, Worn;
			public float GrassCover;      // 0..1 live grass on the strip
			public float CrackCells;      // cells per detail tile (crack size)
			public float CrackStrength;   // 0..1 crack depth/visibility
			public float CrackWidth;      // edge width in cell units
			public float MicroCracks;
			public float Wear;            // footmarks / rough
			public float Smoothness;
		}

		private static PitchLook Look(int type)
		{
			switch (type)
			{
				case 1: // green top
					return new PitchLook { Soil = C(0.56f, 0.53f, 0.36f), SoilDark = C(0.40f, 0.40f, 0.26f), Grass = C(0.33f, 0.45f, 0.20f),
						Worn = C(0.62f, 0.55f, 0.40f), GrassCover = 0.78f, CrackCells = 6f, CrackStrength = 0.12f, CrackWidth = 0.035f, MicroCracks = 0.05f, Wear = 0.25f, Smoothness = 0.22f };
				case 2: // dry, cracked turner
					return new PitchLook { Soil = C(0.80f, 0.70f, 0.52f), SoilDark = C(0.62f, 0.52f, 0.37f), Grass = C(0.62f, 0.60f, 0.40f),
						Worn = C(0.70f, 0.58f, 0.42f), GrassCover = 0.05f, CrackCells = 8f, CrackStrength = 1.0f, CrackWidth = 0.06f, MicroCracks = 0.75f, Wear = 1.0f, Smoothness = 0.12f };
				case 3: // flat road
					return new PitchLook { Soil = C(0.77f, 0.68f, 0.50f), SoilDark = C(0.66f, 0.57f, 0.42f), Grass = C(0.58f, 0.58f, 0.38f),
						Worn = C(0.72f, 0.62f, 0.46f), GrassCover = 0.12f, CrackCells = 6f, CrackStrength = 0.28f, CrackWidth = 0.03f, MicroCracks = 0.2f, Wear = 0.35f, Smoothness = 0.34f };
				default: // standard Test pitch
					return new PitchLook { Soil = C(0.74f, 0.64f, 0.46f), SoilDark = C(0.58f, 0.50f, 0.35f), Grass = C(0.52f, 0.55f, 0.32f),
						Worn = C(0.66f, 0.56f, 0.40f), GrassCover = 0.3f, CrackCells = 7f, CrackStrength = 0.55f, CrackWidth = 0.045f, MicroCracks = 0.4f, Wear = 0.6f, Smoothness = 0.2f };
			}
		}

		private static Color C(float r, float g, float b) => new Color(r, g, b, 1f);

		private static void BakePitch(int type)
		{
			PitchLook L = Look(type);
			string name = PitchNames[type];

			// ---------- Macro map: whole strip, x across (-W/2..W/2), z along (-L/2..L/2)
			const int mw = 512, mh = 4096;
			var macro = new Texture2D(mw, mh, TextureFormat.RGBA32, false);
			var px = new Color[mw * mh];
			float halfW = StripWidth * 0.5f, halfL = StripLength * 0.5f;
			const float stumps = 10.06f, popping = 10.06f - 1.22f, returnX = 1.32f, lineW = 0.05f, strip = 1.525f;
			int seed = 101 + type * 17;
			for (int j = 0; j < mh; j++)
			{
				float z = (j + 0.5f) / mh * StripLength - halfL;
				float az = Mathf.Abs(z);
				for (int i = 0; i < mw; i++)
				{
					float x = (i + 0.5f) / mw * StripWidth - halfW;
					float ax = Mathf.Abs(x);

					// Soil colour with broad patches and fine mottling
					float broad = Fbm(x * 0.9f, z * 0.35f, 4, seed);
					float mottle = Fbm(x * 7f, z * 7f, 3, seed + 5);
					Color c = Color.Lerp(L.SoilDark, L.Soil, Mathf.Clamp01(0.25f + broad * 0.9f));
					c *= 0.94f + mottle * 0.12f;

					// Live grass on the strip (patchy, thinning where it is worn)
					float grassN = Fbm(x * 2.2f, z * 1.4f, 4, seed + 9);
					float wornCentre = Mathf.Exp(-Mathf.Pow((az - 5.5f) / 3.2f, 2f)) * 0.35f; // good-length area scuffs
					float g = Mathf.Clamp01((L.GrassCover - wornCentre * (1f - L.GrassCover) - 0.15f + grassN * 0.5f) * 1.6f);
					c = Color.Lerp(c, L.Grass * (0.85f + mottle * 0.3f), g);

					// Roller lines: very faint bands along the strip
					float roller = Mathf.Sin(x / 0.9f * Mathf.PI * 2f) * 0.012f;
					c *= 1f + roller;

					// Batting guard area and footmarks at both ends
					float wear = 0f;
					// batsman's crease area: between popping crease and stumps, near the middle
					if (az > popping - 0.6f && az < stumps + 0.4f) wear += Mathf.Exp(-ax * ax / 0.25f) * 0.7f;
					// bowler's footmarks: just behind/at popping crease near the return creases
					float fm = Mathf.Exp(-Mathf.Pow((az - (popping + 0.35f)) / 0.45f, 2f)) * Mathf.Exp(-Mathf.Pow((ax - 0.75f) / 0.35f, 2f));
					// follow-through rough outside off stump: 1.5..4.5 m in front of the popping crease
					float rough = Mathf.Exp(-Mathf.Pow((az - (popping - 3.0f)) / 1.3f, 2f)) * Mathf.Exp(-Mathf.Pow((ax - 0.62f) / 0.28f, 2f));
					float spotty = Fbm(x * 9f, z * 9f, 3, seed + 33);
					wear += (fm * 0.9f + rough * 0.7f) * Mathf.Clamp01(spotty * 1.6f - 0.25f);
					wear *= L.Wear;
					c = Color.Lerp(c, L.Worn * (0.82f + spotty * 0.25f), Mathf.Clamp01(wear));

					// Beyond the 3.05 m prepared strip: blend to cut grass of the square
					float edge = Mathf.InverseLerp(strip - 0.04f, strip + 0.08f, ax);
					Color squareGrass = new Color(0.30f, 0.47f, 0.17f) * (0.92f + mottle * 0.16f);
					c = Color.Lerp(c, squareGrass, edge);

					float smooth = Mathf.Lerp(L.Smoothness, 0.18f, edge) * (0.85f + mottle * 0.3f);

					// Creases (white paint, slightly soft edges)
					float paint = 0f;
					paint = Mathf.Max(paint, Line(az, popping, lineW) * (ax < 1.83f + 0.4f ? 1f : 0f));      // popping crease
					paint = Mathf.Max(paint, Line(az, stumps, lineW) * (ax < returnX + lineW * 0.5f ? 1f : 0f)); // bowling crease
					paint = Mathf.Max(paint, Line(ax, returnX, lineW) * (az > popping - lineW * 0.5f && az < stumps + 1.22f ? 1f : 0f)); // return creases
					if (paint > 0f)
					{
						float chalkN = 0.85f + Fbm(x * 30f, z * 30f, 2, seed + 77) * 0.2f;
						c = Color.Lerp(c, new Color(0.93f, 0.93f, 0.9f) * chalkN, paint * 0.95f);
						smooth = Mathf.Lerp(smooth, 0.3f, paint);
					}

					c.a = Mathf.Clamp01(smooth);
					px[j * mw + i] = c;
				}
			}
			macro.SetPixels(px);
			Save(macro, $"Pitch_{name}_Macro.png");

			// ---------- Detail tile: cracks + grain (albedo is neutral grey = no change)
			const int ds = 1024;
			var dAlb = new Texture2D(ds, ds, TextureFormat.RGBA32, false);
			var dNrm = new Texture2D(ds, ds, TextureFormat.RGBA32, false);
			var height = new float[ds * ds];
			var dpx = new Color[ds * ds];
			int n = Mathf.RoundToInt(L.CrackCells);
			int nMicro = n * 3;
			for (int j = 0; j < ds; j++)
			{
				float v = (float)j / ds;
				for (int i = 0; i < ds; i++)
				{
					float u = (float)i / ds;
					// Domain warp so crack lines wander like real shrinkage cracks
					float wx = (Fbm(u * 6f, v * 6f, 3, 900 + type, 6) - 0.5f) * 0.55f;
					float wy = (Fbm(u * 6f + 31f, v * 6f + 17f, 3, 950 + type, 6) - 0.5f) * 0.55f;
					float e = VoronoiEdge(u * n + wx, v * n + wy, n, 700 + type);
					float wJit = L.CrackWidth * (0.6f + Fbm(u * 12f, v * 12f, 2, 980 + type, 12) * 0.9f);
					float crack = 1f - Mathf.SmoothStep(0f, 1f, e / Mathf.Max(0.001f, wJit));
					// Some cracks are closed / faint
					float open = Mathf.Clamp01(Fbm(u * 4f, v * 4f, 2, 990 + type, 4) * 1.8f - 0.35f);
					crack *= open * L.CrackStrength;

					float em = VoronoiEdge(u * nMicro + wx * 2f, v * nMicro + wy * 2f, nMicro, 720 + type);
					float micro = (1f - Mathf.SmoothStep(0f, 1f, em / 0.05f)) * L.MicroCracks * 0.45f
						* Mathf.Clamp01(Fbm(u * 8f, v * 8f, 2, 1000 + type, 8) * 2f - 0.5f);

					float grain = Fbm(u * 64f, v * 64f, 3, 1100 + type, 64);
					float pebbles = Mathf.Clamp01((VNoise(u * 180f, v * 180f, 1200 + type, 180) - 0.82f) * 5f);

					float h = 0.5f + (grain - 0.5f) * 0.25f + pebbles * 0.08f - crack * 0.9f - micro * 0.4f;
					// Crack edges are lifted, curled flakes on a dry surface
					if (type == 2) h += Mathf.Clamp01(1f - e / (wJit * 3f)) * 0.08f * open;

					// Grass blades on green tops
					float blade = 0f;
					if (L.GrassCover > 0.5f)
					{
						float bn = VNoise(u * 220f, v * 40f, 1300, 220);
						blade = Mathf.Clamp01((bn - 0.55f) * 3f) * 0.6f;
						h += blade * 0.15f;
					}
					height[j * ds + i] = h;

					// Neutral detail albedo = 0.5 grey (URP multiplies by 2)
					float a = 0.5f * (0.93f + (grain - 0.5f) * 0.22f + pebbles * 0.05f) * (1f - crack * 0.72f) * (1f - micro * 0.35f);
					Color dc = new Color(a, a, a, 1f);
					if (blade > 0f) dc = Color.Lerp(dc, new Color(0.42f, 0.56f, 0.36f), blade * 0.5f);
					dpx[j * ds + i] = dc;
				}
			}
			Color[] nrmPx = HeightToNormal(height, ds, type == 2 ? 9f : 6f);
			// Photo-scanned soil (Poly Haven, CC0) under the procedural cracks when available
			MixPhoto(PitchPhoto(type), ds, dpx, nrmPx, chroma: 0.25f, contrast: type == 2 ? 1.1f : 0.95f, procWeight: PitchProcWeight[type]);
			dAlb.SetPixels(dpx);
			Save(dAlb, $"Pitch_{name}_Detail.png");
			dNrm.SetPixels(nrmPx);
			Save(dNrm, $"Pitch_{name}_DetailNormal.png");

			Object.DestroyImmediate(macro);
			Object.DestroyImmediate(dAlb);
			Object.DestroyImmediate(dNrm);
		}

		/// <summary>Detail mask across the strip: cracks only on the prepared 3.05 m strip, not on the grass beside it.</summary>
		private static void BakeDetailMask()
		{
			const int w = 256, h = 4;
			var t = new Texture2D(w, h, TextureFormat.RGBA32, false);
			for (int i = 0; i < w; i++)
			{
				float ax = Mathf.Abs((i + 0.5f) / w * StripWidth - StripWidth * 0.5f);
				float a = 1f - Mathf.InverseLerp(1.49f, 1.56f, ax);
				for (int j = 0; j < h; j++) t.SetPixel(i, j, new Color(a, a, a, a));
			}
			Save(t, "Pitch_DetailMask.png");
			Object.DestroyImmediate(t);
		}

		// =====================================================================
		// Poly Haven photo textures (CC0) - optional, procedural fallback
		// =====================================================================

		private const string PhotoFolder = "Assets/Environment/PolyHaven/Textures";
		private const string HdriFolder = "Assets/Environment/PolyHaven/HDRI";
		private const string GrassPhoto = "leafy_grass";
		private static readonly float[] PitchProcWeight = { 0.35f, 0.3f, 0.25f, 0.2f };
		private static readonly string[] SkyHdri =
		{
			"kloofendal_43d_clear_puresky_4k.hdr",
			"kloofendal_48d_partly_cloudy_puresky_4k.hdr",
			"kloofendal_overcast_puresky_4k.hdr",
		};

		private static bool HasPhoto(string slug) =>
			slug != null && File.Exists($"{PhotoFolder}/{slug}_diff_2k.jpg") && File.Exists($"{PhotoFolder}/{slug}_nor_gl_2k.jpg");

		/// <summary>Dry Turner uses big shrinkage cracks; the others a fine-cracked rolled clay.</summary>
		private static string PitchPhoto(int type)
		{
			string s = type == 2 ? "mud_cracked_dry_03" : "dry_ground_01";
			return HasPhoto(s) ? s : null;
		}

		/// <summary>Real-world metres covered by one detail tile on the pitch (photo scans have their own scale).</summary>
		private static float PitchDetailTile(int type) => PitchPhoto(type) == null ? DetailTile : type == 2 ? 1.5f : 2.4f;
		private static float GrassDetailTile => HasPhoto(GrassPhoto) ? 2.0f : GrassTile;

		/// <summary>Loads a square photo and box-filters it down to size x size.</summary>
		private static Color[] LoadPhoto(string file, int size)
		{
			string path = $"{PhotoFolder}/{file}";
			if (!File.Exists(path)) return null;
			var t = new Texture2D(2, 2, TextureFormat.RGBA32, false, true);
			if (!t.LoadImage(File.ReadAllBytes(path))) { Object.DestroyImmediate(t); return null; }
			int sw = t.width, sh = t.height;
			Color[] src = t.GetPixels();
			Object.DestroyImmediate(t);
			if (sw != sh || sw < size) return null;
			int f = sw / size;
			var dst = new Color[size * size];
			float inv = 1f / (f * f);
			for (int j = 0; j < size; j++)
			for (int i = 0; i < size; i++)
			{
				Color acc = Color.clear;
				for (int y = 0; y < f; y++)
				for (int x = 0; x < f; x++)
					acc += src[(j * f + y) * sw + i * f + x];
				dst[j * size + i] = acc * inv;
			}
			return dst;
		}

		private static float Lum(Color c) => c.r * 0.2126f + c.g * 0.7152f + c.b * 0.0722f;

		/// <summary>
		/// Multiplies a photo into a neutral (0.5 = no change) URP detail map and blends its normal map in.
		/// chroma 0 = brightness only; procWeight keeps some of the procedural layer.
		/// </summary>
		private static void MixPhoto(string slug, int size, Color[] detail, Color[] normal, float chroma, float contrast, float procWeight)
		{
			if (slug == null) return;
			Color[] pa = LoadPhoto(slug + "_diff_2k.jpg", size);
			Color[] pn = LoadPhoto(slug + "_nor_gl_2k.jpg", size);
			if (pa == null || pn == null) return;

			Color mean = Color.clear;
			for (int k = 0; k < pa.Length; k++) mean += pa[k];
			mean *= 1f / pa.Length;
			float meanL = Mathf.Max(1e-4f, Lum(mean));

			for (int k = 0; k < pa.Length; k++)
			{
				Color p = pa[k];
				float lr = Lum(p) / meanL;
				float r = Mathf.Lerp(lr, p.r / Mathf.Max(1e-4f, mean.r), chroma);
				float g = Mathf.Lerp(lr, p.g / Mathf.Max(1e-4f, mean.g), chroma);
				float b = Mathf.Lerp(lr, p.b / Mathf.Max(1e-4f, mean.b), chroma);
				Color photo = new Color(
					0.5f + (0.5f * r - 0.5f) * contrast,
					0.5f + (0.5f * g - 0.5f) * contrast,
					0.5f + (0.5f * b - 0.5f) * contrast);
				Color d = detail[k];
				// procedural factor around 1.0, weighted
				Color pf = new Color(1f + (d.r / 0.5f - 1f) * procWeight, 1f + (d.g / 0.5f - 1f) * procWeight, 1f + (d.b / 0.5f - 1f) * procWeight);
				detail[k] = new Color(Mathf.Clamp01(photo.r * pf.r), Mathf.Clamp01(photo.g * pf.g), Mathf.Clamp01(photo.b * pf.b), 1f);

				Vector3 a = new Vector3(pn[k].r * 2f - 1f, pn[k].g * 2f - 1f, pn[k].b * 2f - 1f);
				Vector3 q = new Vector3(normal[k].r * 2f - 1f, normal[k].g * 2f - 1f, normal[k].b * 2f - 1f);
				Vector3 n = new Vector3(a.x + q.x * procWeight, a.y + q.y * procWeight, Mathf.Max(0.05f, a.z)).normalized;
				normal[k] = new Color(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f, 1f);
			}
		}

		/// <summary>
		/// Imports a Poly Haven HDRI as a lat-long sky, finds its sun and returns the Panoramic _Rotation that puts
		/// the sun at the azimuth used by the scene light. Elevation (degrees) is returned through sunElevation.
		/// </summary>
		private static Texture2D ImportHdri(string file, out float rotation, out float sunElevation)
		{
			rotation = 0f; sunElevation = -1f;
			string path = $"{HdriFolder}/{file}";
			if (!File.Exists(path)) return null;
			AssetDatabase.ImportAsset(path);
			var imp = AssetImporter.GetAtPath(path) as TextureImporter;
			if (imp == null) return null;

			// Pass 1: small, uncompressed, readable copy to locate the sun
			imp.textureType = TextureImporterType.Default;
			imp.textureShape = TextureImporterShape.Texture2D;
			imp.sRGBTexture = false;
			imp.mipmapEnabled = false;
			imp.isReadable = true;
			imp.maxTextureSize = 512;
			imp.textureCompression = TextureImporterCompression.Uncompressed;
			imp.SaveAndReimport();
			var small = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
			if (small != null)
			{
				Color[] px = small.GetPixels();
				int w = small.width, h = small.height, best = -1;
				float bestL = 0f;
				for (int j = h / 2; j < h; j++)
				for (int i = 0; i < w; i++)
				{
					float l = Lum(px[j * w + i]);
					if (l > bestL) { bestL = l; best = j * w + i; }
				}
				if (best >= 0)
				{
					float u = (best % w + 0.5f) / w, v = (best / w + 0.5f) / h;
					float az = (0.5f - u) * 360f;          // atan2(z, x) in Skybox/Panoramic lat-long mapping
					sunElevation = v * 180f - 90f;
					// Panoramic rotates the sky mesh: a texture azimuth a appears at a + _Rotation
					rotation = Mathf.Repeat(SunAzimuth - az, 360f);
					Debug.Log($"[EnvironmentBaker] {file}: sun at az {az:F1}, elev {sunElevation:F1} (peak {bestL:F0}) -> rotation {rotation:F1}");
				}
			}

			// Pass 2: final quality
			imp.isReadable = false;
			imp.maxTextureSize = 4096;
			imp.textureCompression = TextureImporterCompression.CompressedHQ;
			imp.wrapModeU = TextureWrapMode.Repeat;
			imp.wrapModeV = TextureWrapMode.Clamp;
			imp.filterMode = FilterMode.Bilinear;
			imp.anisoLevel = 0;
			imp.SaveAndReimport();
			return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
		}

		private static float Line(float coord, float at, float width)
		{
			float d = Mathf.Abs(coord - at);
			return 1f - Mathf.SmoothStep(0f, 1f, (d - width * 0.5f) / 0.008f + 0.5f);
		}

		private static Color[] HeightToNormal(float[] h, int size, float strength)
		{
			var outPx = new Color[size * size];
			for (int j = 0; j < size; j++)
			{
				int jm = (j - 1 + size) % size, jp = (j + 1) % size;
				for (int i = 0; i < size; i++)
				{
					int im = (i - 1 + size) % size, ip = (i + 1) % size;
					float dx = (h[j * size + ip] - h[j * size + im]) * strength;
					float dy = (h[jp * size + i] - h[jm * size + i]) * strength;
					Vector3 nrm = new Vector3(-dx, -dy, 1f).normalized;
					outPx[j * size + i] = new Color(nrm.x * 0.5f + 0.5f, nrm.y * 0.5f + 0.5f, nrm.z * 0.5f + 0.5f, 1f);
				}
			}
			return outPx;
		}

		// =====================================================================
		// Outfield grass
		// =====================================================================

		private static void BakeGrass()
		{
			// Macro: mowing stripes and colour variation over a 160 x 160 m area (u = x, v = z)
			const int ms = 2048;
			const float area = 160f;
			var macro = new Texture2D(ms, ms, TextureFormat.RGBA32, true);
			var px = new Color[ms * ms];
			Color light = new Color(0.36f, 0.55f, 0.20f), dark = new Color(0.24f, 0.41f, 0.13f);
			for (int j = 0; j < ms; j++)
			{
				float z = (j + 0.5f) / ms * area - area * 0.5f;
				for (int i = 0; i < ms; i++)
				{
					float x = (i + 0.5f) / ms * area - area * 0.5f;
					// Stripes parallel to the pitch, 5 m wide, with a soft edge (mower direction reverses)
					float s = Mathf.Sin(x / 5f * Mathf.PI);
					float stripe = Mathf.SmoothStep(0f, 1f, s * 3f * 0.5f + 0.5f);
					// Faint cross-cut stripes
					float cross = Mathf.SmoothStep(0f, 1f, Mathf.Sin(z / 5f * Mathf.PI) * 1.5f * 0.5f + 0.5f);
					float t = stripe * 0.8f + cross * 0.2f;
					Color c = Color.Lerp(dark, light, t);
					float broad = Fbm(x * 0.04f, z * 0.04f, 4, 4000);
					float patch = Fbm(x * 0.35f, z * 0.35f, 3, 4100);
					c *= 0.86f + broad * 0.22f + (patch - 0.5f) * 0.08f;
					// sun-dried patches
					float dry = Mathf.Clamp01((Fbm(x * 0.08f, z * 0.08f, 3, 4200) - 0.66f) * 3f);
					c = Color.Lerp(c, new Color(0.45f, 0.5f, 0.24f), dry * 0.35f);
					c.a = 0.16f + patch * 0.06f;
					px[j * ms + i] = c;
				}
			}
			macro.SetPixels(px);
			macro.Apply(true);
			Save(macro, "Outfield_Macro.png");

			// Detail: blades (neutral), tiling
			const int ds = 1024;
			var alb = new Texture2D(ds, ds, TextureFormat.RGBA32, false);
			var height = new float[ds * ds];
			var dpx = new Color[ds * ds];
			for (int j = 0; j < ds; j++)
			{
				float v = (float)j / ds;
				for (int i = 0; i < ds; i++)
				{
					float u = (float)i / ds;
					float b1 = VNoise(u * 300f, v * 60f, 5000, 300);
					float b2 = VNoise(u * 70f + v * 40f, v * 260f, 5100, 0);
					float clump = Fbm(u * 10f, v * 10f, 3, 5200, 10);
					float blade = Mathf.Max(Mathf.Clamp01((b1 - 0.5f) * 3f), Mathf.Clamp01((b2 - 0.55f) * 3f) * 0.8f);
					float hgt = blade * 0.7f + clump * 0.3f;
					height[j * ds + i] = hgt;
					float a = 0.5f * (0.78f + hgt * 0.4f);
					dpx[j * ds + i] = new Color(a * 0.97f, a * 1.03f, a * 0.92f, 1f);
				}
			}
			Color[] gN = HeightToNormal(height, ds, 3.5f);
			// Brightness-only photo detail: the macro map keeps the outfield a manicured green
			MixPhoto(HasPhoto(GrassPhoto) ? GrassPhoto : null, ds, dpx, gN, chroma: 0f, contrast: 0.7f, procWeight: 0.5f);
			alb.SetPixels(dpx);
			Save(alb, "Grass_Detail.png");
			var nrm = new Texture2D(ds, ds, TextureFormat.RGBA32, false);
			nrm.SetPixels(gN);
			Save(nrm, "Grass_DetailNormal.png");
			Object.DestroyImmediate(macro);
			Object.DestroyImmediate(alb);
			Object.DestroyImmediate(nrm);
		}

		// =====================================================================
		// Sky
		// =====================================================================

		public const float SunAzimuth = -35f; // from +X toward -Z: lights the pavilion facade (+Z end) and the canopy stand

		public static Vector3 SunDirection(int weather)
		{
			// Mid-afternoon sun, to the side of the pitch (+z = bowler -> batsman), never straight down a camera
			float elev = weather == 0 ? 50f : weather == 1 ? 42f : 55f;
			float az = SunAzimuth; // degrees around Y from +x toward +z
			float e = elev * Mathf.Deg2Rad, a = az * Mathf.Deg2Rad;
			return new Vector3(Mathf.Cos(e) * Mathf.Cos(a), Mathf.Sin(e), Mathf.Cos(e) * Mathf.Sin(a)).normalized;
		}

		private static void BakeSky(int weather)
		{
			const int w = 2048, h = 1024;
			var tex = new Texture2D(w, h, TextureFormat.RGBA32, false);
			var px = new Color[w * h];
			Vector3 sun = SunDirection(weather);

			Color zenith, horizon, cloudLit, cloudShade;
			float coverage, softness, sunGlow;
			switch (weather)
			{
				case 0:
					zenith = C(0.16f, 0.36f, 0.78f); horizon = C(0.70f, 0.82f, 0.95f);
					cloudLit = C(1f, 1f, 0.98f); cloudShade = C(0.62f, 0.68f, 0.78f); coverage = 0.22f; softness = 0.10f; sunGlow = 1f; break;
				case 1:
					zenith = C(0.20f, 0.42f, 0.80f); horizon = C(0.72f, 0.83f, 0.94f);
					cloudLit = C(1f, 0.99f, 0.96f); cloudShade = C(0.52f, 0.57f, 0.66f); coverage = 0.48f; softness = 0.12f; sunGlow = 0.85f; break;
				default:
					zenith = C(0.55f, 0.58f, 0.62f); horizon = C(0.80f, 0.82f, 0.84f);
					cloudLit = C(0.86f, 0.87f, 0.89f); cloudShade = C(0.48f, 0.50f, 0.54f); coverage = 0.93f; softness = 0.35f; sunGlow = 0.25f; break;
			}

			for (int j = 0; j < h; j++)
			{
				float v = (j + 0.5f) / h;
				float lat = (1f - v) * Mathf.PI;
				float y = Mathf.Cos(lat);
				float sl = Mathf.Sin(lat);
				for (int i = 0; i < w; i++)
				{
					float u = (i + 0.5f) / w;
					float lon = (0.5f - u) * 2f * Mathf.PI; // matches Skybox/Panoramic lat-long mapping
					Vector3 d = new Vector3(sl * Mathf.Cos(lon), y, sl * Mathf.Sin(lon));

					Color c;
					if (y < 0f)
					{
						c = Color.Lerp(horizon * 0.9f, C(0.30f, 0.32f, 0.28f), Mathf.Clamp01(-y * 4f));
					}
					else
					{
						float t = Mathf.Pow(y, 0.45f);
						c = Color.Lerp(horizon, zenith, t);
						float sd = Mathf.Max(0f, Vector3.Dot(d, sun));
						c += new Color(1f, 0.95f, 0.85f) * (Mathf.Pow(sd, 8f) * 0.25f + Mathf.Pow(sd, 64f) * 0.5f) * sunGlow;
						if (sd > 0.9995f && weather != 2) c = Color.Lerp(c, Color.white, 1f);

						// Clouds on a plane above the ground
						if (y > 0.015f)
						{
							float tt = 1f / y;
							float cx = d.x * tt * 0.9f, cz = d.z * tt * 0.9f;
							float warp = Fbm(cx * 0.6f, cz * 0.6f, 3, 6000 + weather) * 1.2f;
							float dens = Fbm(cx * 1.1f + warp, cz * 1.1f - warp, 6, 6100 + weather);
							if (weather == 2) dens = dens * 0.6f + Fbm(cx * 0.35f, cz * 0.35f, 4, 6200) * 0.4f;
							float cov = Mathf.Clamp01((dens - (1f - coverage)) / softness);
							// Self shadowing: density a little toward the sun
							float dl = Fbm(cx * 1.1f + warp + sun.x * 0.18f, cz * 1.1f - warp + sun.z * 0.18f, 5, 6100 + weather);
							float shade = Mathf.Clamp01(0.55f + (dens - dl) * 4.5f);
							Color cc = Color.Lerp(cloudShade, cloudLit, shade);
							// Silver lining near the sun
							cc += new Color(1f, 0.97f, 0.9f) * Mathf.Pow(Mathf.Max(0f, Vector3.Dot(d, sun)), 12f) * 0.35f * (1f - cov * 0.6f);
							// Far clouds fade into haze
							float haze = Mathf.Clamp01(1f - y * 3.2f);
							cc = Color.Lerp(cc, horizon, haze * 0.55f);
							c = Color.Lerp(c, cc, cov * Mathf.Clamp01(y * 25f));
						}
					}
					c.a = 1f;
					px[j * w + i] = c;
				}
			}
			tex.SetPixels(px);
			Save(tex, $"Sky_{SkyNames[weather]}.png");
			Object.DestroyImmediate(tex);
		}

		// =====================================================================
		// Assets
		// =====================================================================

		private static void Save(Texture2D tex, string file)
		{
			tex.Apply(false);
			File.WriteAllBytes(Path.Combine(Folder, file), tex.EncodeToPNG());
		}

		private static void ConfigureImporters()
		{
			foreach (string guid in AssetDatabase.FindAssets("t:Texture2D", new[] { Folder }))
			{
				string path = AssetDatabase.GUIDToAssetPath(guid);
				var imp = AssetImporter.GetAtPath(path) as TextureImporter;
				if (imp == null) continue;
				string f = Path.GetFileNameWithoutExtension(path);
				imp.textureType = f.EndsWith("Normal") ? TextureImporterType.NormalMap : TextureImporterType.Default;
				imp.sRGBTexture = !f.EndsWith("Normal") && !f.EndsWith("Mask"); // detail albedo is sRGB: mid-grey = neutral in URP
				imp.mipmapEnabled = !f.StartsWith("Sky_");
				imp.wrapMode = f.EndsWith("Detail") || f.EndsWith("DetailNormal") ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
				if (f.StartsWith("Sky_")) { imp.wrapModeU = TextureWrapMode.Repeat; imp.wrapModeV = TextureWrapMode.Clamp; }
				imp.anisoLevel = f.StartsWith("Sky_") ? 0 : 8;
				imp.filterMode = FilterMode.Trilinear;
				imp.maxTextureSize = 4096;
				imp.textureCompression = TextureImporterCompression.CompressedHQ;
				imp.alphaSource = f.EndsWith("_Macro") || f.EndsWith("Mask") ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
				imp.SaveAndReimport();
			}
		}

		private static Texture2D Tex(string file) => AssetDatabase.LoadAssetAtPath<Texture2D>($"{Folder}/{file}.png");

		private static void CreateMaterials()
		{
			Shader lit = Shader.Find("Universal Render Pipeline/Lit");
			for (int i = 0; i < PitchNames.Length; i++)
			{
				string n = PitchNames[i];
				var m = LitMaterial(lit, Tex($"Pitch_{n}_Macro"), Tex($"Pitch_{n}_Detail"), Tex($"Pitch_{n}_DetailNormal"),
					new Vector2(StripWidth / PitchDetailTile(i), StripLength / PitchDetailTile(i)), i == 2 ? 1.25f : 0.9f);
				m.SetTexture("_DetailMask", Tex("Pitch_DetailMask"));
				SaveMaterial(m, $"Pitch_{n}.mat");
			}
			var grass = LitMaterial(lit, Tex("Outfield_Macro"), Tex("Grass_Detail"), Tex("Grass_DetailNormal"),
				new Vector2(160f / GrassDetailTile, 160f / GrassDetailTile), 0.8f);
			SaveMaterial(grass, "Outfield.mat");

			var sunInfo = new System.Text.StringBuilder();
			Shader pano = Shader.Find("Skybox/Panoramic");
			for (int i = 0; i < SkyNames.Length; i++)
			{
				var m = new Material(pano);
				Texture2D hdr = ImportHdri(SkyHdri[i], out float rot, out float elev);
				m.SetTexture("_MainTex", hdr != null ? hdr : Tex($"Sky_{SkyNames[i]}"));
				m.SetFloat("_Mapping", 1f);
				m.SetFloat("_ImageType", 0f);
				m.SetFloat("_Exposure", hdr != null ? 1.0f : (i == 2 ? 1.05f : 1.15f));
				m.SetFloat("_Rotation", hdr != null ? rot : 0f);
				SaveMaterial(m, $"Sky_{SkyNames[i]}.mat");
				// Overcast has no visible sun disc, so keep its preset elevation
				sunInfo.AppendLine($"{SkyNames[i]} {(hdr != null && i != 2 && elev > 5f ? elev : -1f).ToString(System.Globalization.CultureInfo.InvariantCulture)}");
			}
			File.WriteAllText(Path.Combine(Folder, "SkySun.txt"), sunInfo.ToString());
			AssetDatabase.ImportAsset($"{Folder}/SkySun.txt");
		}

		private static Material LitMaterial(Shader lit, Texture2D baseMap, Texture2D detail, Texture2D detailNormal, Vector2 detailTiling, float detailNormalScale)
		{
			var m = new Material(lit);
			m.SetTexture("_BaseMap", baseMap);
			m.SetColor("_BaseColor", Color.white);
			m.SetFloat("_Smoothness", 1f);
			m.SetFloat("_SmoothnessTextureChannel", 1f);
			m.EnableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
			m.SetFloat("_Metallic", 0f);
			m.SetFloat("_SpecularHighlights", 1f);
			m.SetTexture("_DetailAlbedoMap", detail);
			m.SetTexture("_DetailNormalMap", detailNormal);
			m.SetTextureScale("_DetailAlbedoMap", detailTiling);
			m.SetFloat("_DetailAlbedoMapScale", 1f);
			m.SetFloat("_DetailNormalMapScale", detailNormalScale);
			m.EnableKeyword("_DETAIL_MULX2");
			return m;
		}

		private static void SaveMaterial(Material m, string file)
		{
			string path = $"{Folder}/{file}";
			var existing = AssetDatabase.LoadAssetAtPath<Material>(path);
			if (existing != null)
			{
				existing.CopyPropertiesFromMaterial(m);
				existing.shaderKeywords = m.shaderKeywords;
				EditorUtility.SetDirty(existing);
			}
			else
			{
				AssetDatabase.CreateAsset(m, path);
			}
		}
	}
}
