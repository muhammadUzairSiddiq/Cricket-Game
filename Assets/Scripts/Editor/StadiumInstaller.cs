using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Installs the Lord's-inspired ground built by Tools/Blender/build_stadium.py:
	/// bakes its textures (crowd, brick, concrete, advertising boards, foliage, city windows), builds URP
	/// materials, remaps the FBX material slots to them, places the model on the pitch using the orientation
	/// markers, hides the old stadium and adds a full-size field collider.
	/// Menu: Cricket Game / Environment / Install Lord's-Style Stadium.
	/// </summary>
	public static class StadiumInstaller
	{
		private const string ModelPath = "Assets/Environment/Stadium/CricketGroundHD.fbx";
		private const string MatFolder = "Assets/Environment/Stadium/Materials";
		private const string InstanceName = "Cricket Ground HD";

		[MenuItem("Cricket Game/Environment/Install HD Stadium")]
		public static void Install()
		{
			Directory.CreateDirectory(MatFolder);
			var mats = BuildMaterials();
			RemapModel(mats);
			PlaceInScene();
		}

		// =====================================================================
		// Textures
		// =====================================================================

		private static float Hash(int x, int y, int s)
		{
			unchecked
			{
				uint h = (uint)(x * 374761393 + y * 668265263 + s * 144665);
				h = (h ^ (h >> 13)) * 1274126177u;
				h ^= h >> 16;
				return (h & 0xFFFFFF) / 16777215f;
			}
		}

		private static Texture2D SaveTex(Texture2D t, string name, bool linear = false)
		{
			t.Apply();
			string path = $"{MatFolder}/{name}.png";
			File.WriteAllBytes(path, t.EncodeToPNG());
			Object.DestroyImmediate(t);
			AssetDatabase.ImportAsset(path);
			var imp = (TextureImporter)AssetImporter.GetAtPath(path);
			imp.wrapMode = TextureWrapMode.Repeat;
			imp.anisoLevel = 8;
			imp.sRGBTexture = !linear;
			imp.textureCompression = TextureImporterCompression.CompressedHQ;
			imp.SaveAndReimport();
			return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
		}

		private static void Fill(Color[] px, int w, int x0, int y0, int x1, int y1, Color c, int texH)
		{
			for (int y = Mathf.Max(0, y0); y < Mathf.Min(texH, y1); y++)
			for (int x = x0; x < x1; x++)
				px[y * w + ((x % w) + w) % w] = c;
		}

		private static void Ellipse(Color[] px, int w, int h, float cx, float cy, float rx, float ry, Color c)
		{
			for (int y = Mathf.FloorToInt(cy - ry); y <= Mathf.CeilToInt(cy + ry); y++)
			for (int x = Mathf.FloorToInt(cx - rx); x <= Mathf.CeilToInt(cx + rx); x++)
			{
				if (y < 0 || y >= h) continue;
				float dx = (x - cx) / rx, dy = (y - cy) / ry;
				if (dx * dx + dy * dy <= 1f) px[y * w + ((x % w) + w) % w] = c;
			}
		}

		/// <summary>4 rows x 16 seats of spectators: 8 m along the stand x 3.2 m up the slope.</summary>
		private static Texture2D CrowdTexture()
		{
			const int w = 1024, h = 512;
			var px = new Color[w * h];
			Color riser = new Color(0.42f, 0.42f, 0.41f), tread = new Color(0.55f, 0.55f, 0.53f);
			Color[] shirts =
			{
				new Color(0.95f, 0.95f, 0.93f), new Color(0.92f, 0.9f, 0.85f), new Color(0.2f, 0.3f, 0.55f), new Color(0.12f, 0.15f, 0.25f),
				new Color(0.75f, 0.15f, 0.15f), new Color(0.95f, 0.75f, 0.2f), new Color(0.35f, 0.55f, 0.8f), new Color(0.85f, 0.5f, 0.55f),
				new Color(0.2f, 0.45f, 0.25f), new Color(0.6f, 0.6f, 0.62f), new Color(0.1f, 0.1f, 0.1f), new Color(0.55f, 0.35f, 0.25f)
			};
			Color[] skins = { new Color(0.93f, 0.76f, 0.64f), new Color(0.80f, 0.6f, 0.45f), new Color(0.55f, 0.38f, 0.26f), new Color(0.36f, 0.24f, 0.17f) };
			Color seatA = new Color(0.9f, 0.9f, 0.88f), seatB = new Color(0.18f, 0.36f, 0.22f);
			const int rows = 4, seats = 16;
			int rowH = h / rows, seatW = w / seats;
			for (int r = 0; r < rows; r++)
			{
				int y0 = r * rowH;
				Fill(px, w, 0, y0, w, y0 + rowH / 3, riser, h);
				Fill(px, w, 0, y0 + rowH / 3, w, y0 + rowH, tread, h);
				for (int s = 0; s < seats; s++)
				{
					int x0 = s * seatW;
					// seat back
					Color seat = (r + s / 4) % 2 == 0 ? seatA : seatB;
					Fill(px, w, x0 + 6, y0 + rowH / 3, x0 + seatW - 6, y0 + (int)(rowH * 0.62f), seat * 0.95f, h);
					if (Hash(s, r, 11) < 0.12f) continue; // empty seat
					// person: torso, arms, head (+ sometimes a hat)
					float jitter = (Hash(s, r, 12) - 0.5f) * 10f;
					Color shirt = shirts[(int)(Hash(s, r, 13) * shirts.Length) % shirts.Length] * (0.85f + Hash(s, r, 14) * 0.2f);
					Color skin = skins[(int)(Hash(s, r, 15) * skins.Length) % skins.Length];
					float cx = x0 + seatW * 0.5f + jitter;
					Ellipse(px, w, h, cx, y0 + rowH * 0.45f, seatW * 0.36f, rowH * 0.28f, shirt);
					Ellipse(px, w, h, cx, y0 + rowH * 0.80f, seatW * 0.17f, rowH * 0.15f, skin);
					float hat = Hash(s, r, 16);
					if (hat < 0.2f) Ellipse(px, w, h, cx, y0 + rowH * 0.9f, seatW * 0.22f, rowH * 0.06f, hat < 0.1f ? new Color(0.95f, 0.95f, 0.9f) : new Color(0.15f, 0.2f, 0.4f));
					else Ellipse(px, w, h, cx, y0 + rowH * 0.9f, seatW * 0.16f, rowH * 0.07f, new Color(0.12f, 0.1f, 0.08f) * (0.6f + hat));
				}
			}
			var t = new Texture2D(w, h, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		/// <summary>Running-bond London stock / red brick, 2 m x 2 m tile.</summary>
		private static Texture2D BrickTexture()
		{
			const int s = 512;
			var px = new Color[s * s];
			float pxPerM = s / 2f;
			float bw = 0.225f * pxPerM, bh = 0.075f * pxPerM, mortar = 0.01f * pxPerM;
			for (int y = 0; y < s; y++)
			{
				int row = Mathf.FloorToInt(y / bh);
				float off = (row % 2) * bw * 0.5f;
				for (int x = 0; x < s; x++)
				{
					float xx = x + off;
					int col = Mathf.FloorToInt(xx / bw);
					float fx = xx - col * bw, fy = y - row * bh;
					bool m = fx < mortar || fy < mortar;
					float n = Hash(col, row, 3);
					Color brick = Color.Lerp(new Color(0.50f, 0.20f, 0.13f), new Color(0.66f, 0.33f, 0.22f), n) * (0.9f + Hash(x, y, 4) * 0.12f);
					px[y * s + x] = m ? new Color(0.72f, 0.68f, 0.6f) : brick;
				}
			}
			var t = new Texture2D(s, s, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		private static Texture2D NoiseTexture(Color a, Color b, float scale, int seed, int size = 256)
		{
			var px = new Color[size * size];
			for (int y = 0; y < size; y++)
			for (int x = 0; x < size; x++)
			{
				float n = Mathf.PerlinNoise(x * scale / size * 8f + seed, y * scale / size * 8f + seed * 2) * 0.7f + Hash(x, y, seed) * 0.3f;
				px[y * size + x] = Color.Lerp(a, b, n);
			}
			var t = new Texture2D(size, size, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		/// <summary>Generic LED board loop (abstract sponsor-free graphics), 8 m per tile.</summary>
		private static Texture2D AdBoardTexture()
		{
			const int w = 1024, h = 128;
			var px = new Color[w * h];
			Color[] bgs = { new Color(0.05f, 0.18f, 0.45f), new Color(0.75f, 0.08f, 0.12f), new Color(0.05f, 0.4f, 0.25f), new Color(0.95f, 0.7f, 0.1f) };
			int panels = 2;
			for (int p = 0; p < panels; p++)
			{
				Color bg = bgs[p * 2 % bgs.Length], fg = p == 1 ? Color.black : Color.white;
				int x0 = p * w / panels, x1 = (p + 1) * w / panels;
				Fill(px, w, x0, 0, x1, h, bg, h);
				// abstract wordmark bars + a roundel
				for (int k = 0; k < 5; k++)
					Fill(px, w, x0 + 120 + k * 52, 42, x0 + 120 + k * 52 + 38, 86, fg, h);
				Ellipse(px, w, h, x0 + 60, 64, 28, 28, fg);
				Ellipse(px, w, h, x0 + 60, 64, 16, 16, bg);
				Fill(px, w, x0 + 400, 52, x1 - 30, 76, fg * 0.9f, h);
			}
			var t = new Texture2D(w, h, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		private static Texture2D WindowsTexture()
		{
			const int s = 256;
			var px = new Color[s * s];
			for (int y = 0; y < s; y++)
			for (int x = 0; x < s; x++)
			{
				bool win = (x % 32) > 8 && (y % 40) > 12;
				float lit = Hash(x / 32, y / 40, 9);
				px[y * s + x] = win ? Color.Lerp(new Color(0.18f, 0.22f, 0.27f), new Color(0.45f, 0.5f, 0.55f), lit * 0.6f) : new Color(0.68f, 0.66f, 0.62f);
			}
			var t = new Texture2D(s, s, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		// =====================================================================
		// Materials
		// =====================================================================

		private const string PhotoFolder = "Assets/Environment/PolyHaven/Building";

		/// <summary>Poly Haven photo texture (CC0) set: albedo + OpenGL normal map. Returns null if missing.</summary>
		private static (Texture2D albedo, Texture2D normal) Photo(string slug)
		{
			string a = $"{PhotoFolder}/{slug}_diff_2k.jpg", n = $"{PhotoFolder}/{slug}_nor_gl_2k.jpg";
			if (!File.Exists(a) || !File.Exists(n)) return (null, null);
			foreach (var (path, isNormal) in new[] { (a, false), (n, true) })
			{
				var imp = AssetImporter.GetAtPath(path) as TextureImporter;
				if (imp == null) continue;
				var wantType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
				if (imp.textureType != wantType || imp.anisoLevel != 8)
				{
					imp.textureType = wantType;
					imp.sRGBTexture = !isNormal;
					imp.wrapMode = TextureWrapMode.Repeat;
					imp.anisoLevel = 8;
					imp.maxTextureSize = 2048;
					imp.textureCompression = TextureImporterCompression.CompressedHQ;
					imp.SaveAndReimport();
				}
			}
			return (AssetDatabase.LoadAssetAtPath<Texture2D>(a), AssetDatabase.LoadAssetAtPath<Texture2D>(n));
		}

		/// <summary>8 x 4 atlas of seated spectators on transparent cells (card = 0.56 m x 1.0 m).</summary>
		private static Texture2D PeopleTexture()
		{
			const int cols = 8, rows = 4, cw = 256, ch = 512, w = cols * cw, h = rows * ch;
			var px = new Color[w * h];
			Color bg = new Color(0.25f, 0.22f, 0.2f, 0f);
			for (int i = 0; i < px.Length; i++) px[i] = bg;
			Color[] shirts =
			{
				new Color(0.95f, 0.95f, 0.93f), new Color(0.9f, 0.88f, 0.82f), new Color(0.18f, 0.28f, 0.55f), new Color(0.1f, 0.13f, 0.24f),
				new Color(0.78f, 0.14f, 0.14f), new Color(0.96f, 0.76f, 0.2f), new Color(0.38f, 0.58f, 0.82f), new Color(0.86f, 0.5f, 0.56f),
				new Color(0.16f, 0.42f, 0.24f), new Color(0.58f, 0.6f, 0.62f), new Color(0.08f, 0.08f, 0.09f), new Color(0.55f, 0.36f, 0.24f),
				new Color(0.95f, 0.55f, 0.15f), new Color(0.45f, 0.25f, 0.55f), new Color(0.2f, 0.55f, 0.6f), new Color(0.92f, 0.92f, 0.65f)
			};
			Color[] skins = { new Color(0.94f, 0.78f, 0.66f), new Color(0.84f, 0.64f, 0.48f), new Color(0.66f, 0.46f, 0.32f), new Color(0.45f, 0.3f, 0.2f), new Color(0.3f, 0.2f, 0.14f) };
			Color[] hairs = { new Color(0.08f, 0.06f, 0.05f), new Color(0.25f, 0.16f, 0.08f), new Color(0.55f, 0.4f, 0.22f), new Color(0.7f, 0.68f, 0.64f), new Color(0.15f, 0.12f, 0.1f) };

			void Blob(int ox, int oy, float cx, float cy, float rx, float ry, Color c, bool shade)
			{
				for (int y = Mathf.Max(0, (int)(cy - ry)); y <= Mathf.Min(ch - 1, (int)(cy + ry)); y++)
				for (int x = Mathf.Max(0, (int)(cx - rx)); x <= Mathf.Min(cw - 1, (int)(cx + rx)); x++)
				{
					float dx = (x - cx) / rx, dy = (y - cy) / ry;
					float d = dx * dx + dy * dy;
					if (d > 1f) continue;
					float k = shade ? 0.72f + 0.28f * Mathf.Sqrt(1f - Mathf.Min(1f, dx * dx)) * (0.85f + 0.15f * (y - (cy - ry)) / (2f * ry)) : 1f;
					Color o = c * k;
					o.a = 1f;
					px[(oy + y) * w + ox + x] = o;
				}
			}

			for (int r = 0; r < rows; r++)
			for (int c = 0; c < cols; c++)
			{
				int ox = c * cw, oy = r * ch, id = r * cols + c;
				float cx = cw * 0.5f + (Hash(id, 1, 3) - 0.5f) * 16f;
				Color shirt = shirts[(int)(Hash(id, 2, 3) * shirts.Length) % shirts.Length];
				Color skin = skins[(int)(Hash(id, 3, 3) * skins.Length) % skins.Length];
				Color hair = hairs[(int)(Hash(id, 4, 3) * hairs.Length) % hairs.Length];
				bool cheering = Hash(id, 5, 3) < 0.14f;
				bool shortSleeve = Hash(id, 6, 3) < 0.55f;
				float broad = 0.9f + Hash(id, 7, 3) * 0.25f;
				// torso (shoulders ~ y 300), arms, neck, head
				Blob(ox, oy, cx, 170, 74 * broad, 140, shirt, true);
				Blob(ox, oy, cx, 285, 82 * broad, 34, shirt, true);
				if (cheering)
				{
					Blob(ox, oy, cx - 70 * broad, 360, 17, 80, shortSleeve ? skin : shirt, true);
					Blob(ox, oy, cx + 70 * broad, 360, 17, 80, shortSleeve ? skin : shirt, true);
					Blob(ox, oy, cx - 66 * broad, 445, 16, 18, skin, true);
					Blob(ox, oy, cx + 66 * broad, 445, 16, 18, skin, true);
				}
				else
				{
					Blob(ox, oy, cx - 78 * broad, 205, 20, 88, shirt, true);
					Blob(ox, oy, cx + 78 * broad, 205, 20, 88, shirt, true);
					if (shortSleeve)
					{
						Blob(ox, oy, cx - 80 * broad, 150, 16, 48, skin, true);
						Blob(ox, oy, cx + 80 * broad, 150, 16, 48, skin, true);
					}
				}
				Blob(ox, oy, cx, 318, 20, 22, skin * 0.9f, false);
				Blob(ox, oy, cx, 372, 40, 50, skin, true);
				float hat = Hash(id, 8, 3);
				if (hat < 0.18f)
				{
					Color hc = hat < 0.09f ? new Color(0.95f, 0.93f, 0.85f) : new Color(0.15f, 0.22f, 0.45f);
					Blob(ox, oy, cx, 404, 62, 12, hc, false);    // brim
					Blob(ox, oy, cx, 420, 40, 26, hc, true);     // crown
				}
				else if (hat < 0.32f)
				{
					Color cap = shirts[(int)(Hash(id, 9, 3) * shirts.Length) % shirts.Length];
					Blob(ox, oy, cx, 408, 42, 24, cap, true);
					Blob(ox, oy, cx + 18, 396, 34, 8, cap * 0.85f, false);
				}
				else
				{
					Blob(ox, oy, cx, 402, 42, 28, hair, true);
				}
				if (Hash(id, 10, 3) < 0.3f) Blob(ox, oy, cx, 378, 30, 7, new Color(0.05f, 0.05f, 0.06f), false); // sunglasses
			}
			var t = new Texture2D(w, h, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		/// <summary>Aluminium cladding: soft panel seams on a 1 x 1 UV tile (UVs are already 2.4 m per unit).</summary>
		private static Texture2D PanelTexture()
		{
			const int s = 512;
			var px = new Color[s * s];
			for (int y = 0; y < s; y++)
			for (int x = 0; x < s; x++)
			{
				bool seam = x < 3 || y < 3;
				float n = 0.96f + Hash(x / 8, y / 8, 5) * 0.03f;
				px[y * s + x] = seam ? new Color(0.62f, 0.64f, 0.67f) : new Color(n, n, n * 1.01f);
			}
			var t = new Texture2D(s, s, TextureFormat.RGBA32, true);
			t.SetPixels(px);
			return t;
		}

		private static Dictionary<string, Material> BuildMaterials()
		{
			var concreteFallback = SaveTex(NoiseTexture(new Color(0.56f, 0.55f, 0.52f), new Color(0.70f, 0.69f, 0.66f), 3f, 21), "T_Concrete");
			var foliage = SaveTex(NoiseTexture(new Color(0.10f, 0.20f, 0.07f), new Color(0.30f, 0.45f, 0.16f), 6f, 31), "T_Foliage");
			var path = SaveTex(NoiseTexture(new Color(0.48f, 0.46f, 0.42f), new Color(0.60f, 0.58f, 0.53f), 5f, 41), "T_Path");
			var ads = SaveTex(AdBoardTexture(), "T_AdBoard");
			var windows = SaveTex(WindowsTexture(), "T_Windows");
			var panels = SaveTex(PanelTexture(), "T_Panels");
			var peopleTex = SaveTex(PeopleTexture(), "T_People");
			var pimp = (TextureImporter)AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(peopleTex));
			pimp.alphaIsTransparency = true;
			pimp.mipMapsPreserveCoverage = true;
			pimp.alphaTestReferenceValue = 0.5f;
			pimp.wrapMode = TextureWrapMode.Clamp;
			pimp.SaveAndReimport();

			var brick = Photo("red_brick_03");
			var concrete = Photo("concrete_wall_008");
			var plaster = Photo("white_plaster_02");
			var sheet = Photo("box_profile_metal_sheet");
			var slate = Photo("roof_slates_02");
			var plate = Photo("metal_plate");
			Texture2D concA = concrete.albedo != null ? concrete.albedo : concreteFallback;

			var m = new Dictionary<string, Material>
			{
				["Concrete"] = Mat("Concrete", new Color(0.92f, 0.91f, 0.88f), concA, Tile(2.71f), 0.18f, 0f, concrete.normal),
				["ConcreteDark"] = Mat("ConcreteDark", new Color(0.55f, 0.55f, 0.54f), concA, Tile(2.71f), 0.12f, 0f, concrete.normal),
				["Seat"] = Mat("Seat", new Color(0.9f, 0.91f, 0.92f), null, Vector2.one, 0.55f),
				["People"] = Cutout(Mat("People", Color.white, peopleTex, Vector2.one, 0.15f)),
				["RoofSheet"] = Mat("RoofSheet", new Color(0.88f, 0.89f, 0.9f), sheet.albedo, Tile(2f), 0.45f, 0.3f, sheet.normal),
				["RoofUnder"] = Mat("RoofUnder", new Color(0.74f, 0.76f, 0.78f), plate.albedo, Tile(2f), 0.35f, 0.3f, plate.normal),
				["Cladding"] = Mat("Cladding", new Color(0.82f, 0.84f, 0.86f), sheet.albedo, Tile(2f), 0.4f, 0.3f, sheet.normal),
				["Fascia"] = Mat("Fascia", new Color(0.95f, 0.95f, 0.95f), null, Vector2.one, 0.5f),
				["Canvas"] = Mat("Canvas", new Color(0.97f, 0.97f, 0.96f), null, Vector2.one, 0.3f),
				["Steel"] = Mat("Steel", new Color(0.86f, 0.87f, 0.89f), null, Vector2.one, 0.55f, 0.35f),
				["Brick"] = Mat("Brick", Color.white, brick.albedo, Tile(1f), 0.1f, 0f, brick.normal),
				["Stone"] = Mat("Stone", new Color(0.97f, 0.88f, 0.74f), plaster.albedo, Tile(1f), 0.15f, 0f, plaster.normal),
				["Slate"] = Mat("Slate", new Color(0.85f, 0.88f, 0.92f), slate.albedo, Tile(3f), 0.35f, 0f, slate.normal),
				["Lead"] = Mat("Lead", new Color(0.36f, 0.41f, 0.43f), plate.albedo, Tile(1.5f), 0.45f, 0.55f, plate.normal),
				["Glass"] = Mat("Glass", new Color(0.07f, 0.09f, 0.12f), null, Vector2.one, 0.95f, 0.6f),
				["Frame"] = Mat("Frame", new Color(0.95f, 0.95f, 0.94f), null, Vector2.one, 0.45f),
				["IronGreen"] = Mat("IronGreen", new Color(0.06f, 0.18f, 0.11f), null, Vector2.one, 0.5f, 0.4f),
				["Gilt"] = Mat("Gilt", new Color(0.9f, 0.7f, 0.3f), null, Vector2.one, 0.75f, 1f),
				["Clock"] = Mat("Clock", new Color(0.96f, 0.94f, 0.86f), null, Vector2.one, 0.6f),
				["Railing"] = Mat("Railing", new Color(0.95f, 0.95f, 0.95f), null, Vector2.one, 0.5f, 0.3f),
				["MediaShell"] = Mat("MediaShell", new Color(0.95f, 0.96f, 0.97f), panels, Vector2.one, 0.8f, 0.55f),
				["Sightscreen"] = Mat("Sightscreen", new Color(0.94f, 0.94f, 0.93f), null, Vector2.one, 0.05f),
				["AdBoard"] = Emissive(Mat("AdBoard", Color.white, ads, Vector2.one, 0.6f), ads, 0.9f),
				["Rope"] = Mat("Rope", new Color(0.12f, 0.15f, 0.42f), null, Vector2.one, 0.2f),
				["Screen"] = Emissive(Mat("Screen", new Color(0.05f, 0.06f, 0.07f), null, Vector2.one, 0.85f), null, 0f),
				["LightPanel"] = Emissive(Mat("LightPanel", new Color(0.9f, 0.9f, 0.85f), null, Vector2.one, 0.6f), null, 0.6f),
				["Foliage"] = Mat("Foliage", Color.white, foliage, new Vector2(0.25f, 0.25f), 0.08f),
				["Bark"] = Mat("Bark", new Color(0.32f, 0.27f, 0.22f), null, Vector2.one, 0.1f),
				["CityA"] = Mat("CityA", new Color(0.95f, 0.93f, 0.9f), windows, new Vector2(1f / 8f, 1f / 10f), 0.4f),
				["CityB"] = Mat("CityB", new Color(0.8f, 0.86f, 0.92f), windows, new Vector2(1f / 8f, 1f / 10f), 0.5f),
				["Flag"] = Mat("Flag", new Color(0.75f, 0.1f, 0.12f), null, Vector2.one, 0.2f),
				["Path"] = Mat("Path", Color.white, path, new Vector2(0.3f, 0.3f), 0.15f),
			};
			AssetDatabase.SaveAssets();
			return m;
		}

		private static Vector2 Tile(float metres) => new Vector2(1f / metres, 1f / metres);

		private static Material Cutout(Material m)
		{
			m.SetFloat("_AlphaClip", 1f);
			m.SetFloat("_Cutoff", 0.5f);
			m.EnableKeyword("_ALPHATEST_ON");
			m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.AlphaTest;
			EditorUtility.SetDirty(m);
			return m;
		}

		private static Material Mat(string name, Color color, Texture2D tex, Vector2 tiling, float smoothness, float metallic = 0f, Texture2D normal = null)
		{
			string path = $"{MatFolder}/M_{name}.mat";
			var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
			if (mat == null)
			{
				mat = new Material(Shader.Find("Universal Render Pipeline/Lit"));
				AssetDatabase.CreateAsset(mat, path);
			}
			mat.SetColor("_BaseColor", color);
			mat.SetTexture("_BaseMap", tex);
			mat.SetTextureScale("_BaseMap", tiling);
			mat.SetFloat("_Smoothness", smoothness);
			mat.SetFloat("_Metallic", metallic);
			if (normal != null)
			{
				mat.SetTexture("_BumpMap", normal);
				mat.SetFloat("_BumpScale", 1f);
				mat.EnableKeyword("_NORMALMAP");
			}
			else
			{
				mat.SetTexture("_BumpMap", null);
				mat.DisableKeyword("_NORMALMAP");
			}
			mat.SetFloat("_Cull", 0f); // two-sided: stands are seen from the field and from above
			mat.doubleSidedGI = true;
			EditorUtility.SetDirty(mat);
			return mat;
		}

		private static Material Emissive(Material m, Texture2D tex, float strength)
		{
			m.EnableKeyword("_EMISSION");
			m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeIndirectEmission;
			m.SetColor("_EmissionColor", Color.white * strength);
			if (tex != null)
			{
				m.SetTexture("_EmissionMap", tex);
				m.SetTextureScale("_EmissionMap", m.GetTextureScale("_BaseMap"));
			}
			EditorUtility.SetDirty(m);
			return m;
		}

		// =====================================================================
		// Model
		// =====================================================================

		private static void RemapModel(Dictionary<string, Material> mats)
		{
			var imp = AssetImporter.GetAtPath(ModelPath) as ModelImporter;
			if (imp == null)
			{
				Debug.LogError("StadiumInstaller: model not found at " + ModelPath + " - run Tools/Blender/build_stadium_hd.py first.");
				return;
			}
			imp.globalScale = 1f;
			imp.useFileScale = true;
			imp.importCameras = false;
			imp.importLights = false;
			imp.importAnimation = false;
			imp.animationType = ModelImporterAnimationType.None;
			imp.importNormals = ModelImporterNormals.Import;
			imp.isReadable = false;
			imp.meshCompression = ModelImporterMeshCompression.Off;
			imp.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
			imp.materialLocation = ModelImporterMaterialLocation.InPrefab;
			foreach (var kv in mats)
				imp.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), kv.Key), kv.Value);
			imp.SaveAndReimport();
		}

		private static void PlaceInScene()
		{
			var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
			if (model == null) return;

			var controller = Object.FindAnyObjectByType<BowlingController>();
			var pitch = CricketGame.Gameplay.PitchGeometry.Resolve(controller);
			if (!pitch.IsValid)
			{
				Debug.LogError("StadiumInstaller: could not resolve the pitch.");
				return;
			}

			var old = GameObject.Find(InstanceName);
			if (old != null) Object.DestroyImmediate(old);
			var older = GameObject.Find("Lords Style Ground");
			if (older != null) Object.DestroyImmediate(older);

			var parent = GameObject.Find("MODELS");
			var go = (GameObject)PrefabUtility.InstantiatePrefab(model, parent != null ? parent.transform : null);
			go.name = InstanceName;
			go.transform.position = Vector3.zero;
			go.transform.rotation = Quaternion.identity;
			go.transform.localScale = Vector3.one;

			// Align the model's +Y (Blender) marker with the pitch forward and its +Z marker with world up
			Transform fwdM = FindDeep(go.transform, "ORIENT_FORWARD_PlusY");
			Transform upM = FindDeep(go.transform, "ORIENT_UP_PlusZ");
			if (fwdM != null && upM != null)
			{
				Vector3 f = fwdM.position - go.transform.position;
				Vector3 u = upM.position - go.transform.position;
				Quaternion current = Quaternion.LookRotation(f.normalized, u.normalized);
				Quaternion wanted = Quaternion.LookRotation(pitch.Forward, Vector3.up);
				go.transform.rotation = wanted * Quaternion.Inverse(current) * go.transform.rotation;
				float scale = 100f / Mathf.Max(0.001f, f.magnitude); // markers are 100 m from the origin
				if (Mathf.Abs(scale - 1f) > 0.01f) go.transform.localScale *= scale;
			}
			go.transform.position = new Vector3(pitch.Middle.x, pitch.GroundY - 0.005f, pitch.Middle.z);
			foreach (var r in go.GetComponentsInChildren<Renderer>())
			{
				r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
				r.receiveShadows = true;
			}
			foreach (Transform t in go.GetComponentsInChildren<Transform>())
				if (t.name.StartsWith("ORIENT_")) t.gameObject.SetActive(false);

			// Full-size field collider so the ball never falls off the edge of the old, smaller ground
			var field = new GameObject("Field Collider");
			field.transform.SetParent(go.transform, true);
			field.transform.position = new Vector3(pitch.Middle.x, pitch.GroundY - 0.5f, pitch.Middle.z);
			field.transform.rotation = Quaternion.LookRotation(pitch.Forward, Vector3.up);
			field.transform.localScale = Vector3.one;
			var box = field.AddComponent<BoxCollider>();
			box.size = new Vector3(170f, 1f, 170f);
			field.tag = "Untagged";

			// Hide the old stadium bowl (keep everything gameplay-related)
			var oldStadium = GameObject.Find("MODELS/karachi stadium");
			if (oldStadium != null) oldStadium.SetActive(false);

			EditorSceneManager.MarkSceneDirty(go.scene);
			EditorSceneManager.SaveScene(go.scene);
			Selection.activeGameObject = go;
			Debug.Log("[StadiumInstaller] Lord's-style ground installed and scene saved.");
		}

		private static Transform FindDeep(Transform t, string name)
		{
			if (t.name == name) return t;
			foreach (Transform c in t)
			{
				var r = FindDeep(c, name);
				if (r != null) return r;
			}
			return null;
		}
	}
}
