using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Turns the players of Tools/Blender/out/players (one FBX and a texture folder each) into bowler prefabs in
	/// Resources/Bowlers: the scripts and settings of the old prefab, the skeleton, skin and kit of the new player.
	/// </summary>
	public class PlayerBodyImporter : AssetPostprocessor
	{
		private const string Source = "Tools/Blender/out/players", Root = "Assets/MODELS/Players/", Out = "Assets/Resources/Bowlers/";

		/// <summary>Bowling prefab each bowler is built on (bowling arm and deliveries).</summary>
		private static readonly Dictionary<string, string> Base = new Dictionary<string, string>
		{
			{ "idris", "L Swing Bowler" }, { "kwame", "L Swing Bowler" }, { "tobias", "L Swing Bowler" }, { "nuwan", "Orthodox Spinner" },
			{ "zayn", "R Swing Bowler" }, { "storm", "R Swing Bowler" }, { "callum", "R Swing Bowler" }, { "grace", "R Swing Bowler" }, { "owen", "Seam Bowler" },
			{ "bilal", "OFF Spinner" }, { "sameer", "Leg Spinner" }, { "mira", "Leg Spinner" }, { "kiran", "Leg Spinner" }, { "mystic", "Leg Spinner" },
		};

		/// <summary>Batters: their body gets every clip of the batting set and goes to Resources/Players/bat_[id].</summary>
		private static readonly string[] Batters = { "faris", "rayan", "zeeshan", "omar", "haris", "kamran", "elias", "danish", "marcus", "titan", "ayla", "tessa", "rohail", "dev", "clubbat" };

		/// <summary>The unnamed club player: fielders, and bowlers without a card. One prefab for each bowling style, club_[style].</summary>
		private const string Clubman = "clubman";

		private void OnPreprocessModel()
		{
			if (!assetPath.StartsWith(Root)) return;
			var mi = (ModelImporter)assetImporter;
			if (Batters.Contains(Path.GetFileNameWithoutExtension(assetPath))) mi.animationType = ModelImporterAnimationType.Legacy;
			else { mi.animationType = ModelImporterAnimationType.Human; mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel; }
			mi.materialImportMode = ModelImporterMaterialImportMode.None;
			mi.importAnimation = mi.importCameras = mi.importLights = false;
			mi.importTangents = ModelImporterTangents.CalculateMikk;
		}

		private void OnPreprocessTexture()
		{
			if (!assetPath.StartsWith(Root)) return;
			var ti = (TextureImporter)assetImporter;
			bool normal = assetPath.EndsWith("_normal.png"), cut = assetPath.EndsWith("_Hair.png") || assetPath.EndsWith("_Beard.png");
			ti.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default;
			ti.alphaIsTransparency = cut;
			ti.mipMapsPreserveCoverage = cut; ti.alphaTestReferenceValue = 0.4f;
			ti.anisoLevel = 2;
			int size = assetPath.EndsWith("_Eye.png") ? 256 : assetPath.EndsWith("_Skin.png") || assetPath.EndsWith("_Jersey.png") || assetPath.Contains("faris_Jersey") ? 2048 : 1024;
			ti.maxTextureSize = size;
			foreach (var p in new[] { "Android", "iPhone" })
			{
				var s = ti.GetPlatformTextureSettings(p);
				s.overridden = true; s.maxTextureSize = size; s.format = TextureImporterFormat.ASTC_6x6;
				ti.SetPlatformTextureSettings(s);
			}
		}

		[MenuItem("Cricket Game/Players/Import Player Bodies")]
		public static void Import() => Import(null);

		/// <summary>One player only, or everybody with null.</summary>
		public static void Import(string only)
		{
			if (!Directory.Exists(Source)) return;
			Directory.CreateDirectory(Out);
			foreach (var fbx in Directory.GetFiles(Source, "*.fbx"))
			{
				string id = Path.GetFileNameWithoutExtension(fbx);
				if (id.StartsWith("_") || !Base.ContainsKey(id) && !Batters.Contains(id) && id != Clubman || only != null && id != only) continue;
				Directory.CreateDirectory(Root + id);
				File.Copy(fbx, Root + id + "/" + id + ".fbx", true);
				foreach (var t in Directory.GetFiles(Source + "/" + id, "*.png")) File.Copy(t, Root + id + "/" + Path.GetFileName(t), true);
				AssetDatabase.Refresh();
				if (Batters.Contains(id)) BuildBatter(id);
				else if (id == Clubman) foreach (var style in Base.Values.Distinct()) Build(id, style, "club_" + style);
				else Build(id, Base[id], "bowl_" + id);
			}
			AssetDatabase.SaveAssets();
		}

		/// <summary>Parts that are one plain colour (the linear values of game_player.py).</summary>
		private static readonly Dictionary<string, Color> Plain = new Dictionary<string, Color>
		{
			{ "Socks", new Color(0.62f, 0.63f, 0.62f) }, { "Lace", new Color(0.80f, 0.81f, 0.80f) }, { "Teeth", new Color(0.62f, 0.56f, 0.46f) },
			{ "Tongue", new Color(0.30f, 0.08f, 0.07f) }, { "Lash", new Color(0.012f, 0.009f, 0.007f) }, { "Band", new Color(0.01f, 0.045f, 0.024f) },
			{ "Grille", new Color(0.16f, 0.17f, 0.18f) },
		};

		/// <summary>Headbands and other plain bands: the dark colour of the player's own kit (kit_designs.py).</summary>
		private static readonly Dictionary<string, string> Band = new Dictionary<string, string>
		{
			{ "rayan", "#064b50" }, { "omar", "#0c1f63" }, { "zeeshan", "#12204f" }, { "kamran", "#151416" }, { "marcus", "#0b4a2c" }, { "haris", "#14285c" }, { "elias", "#1b1d22" }, { "danish", "#1a1748" }, { "titan", "#3d0712" }, { "ayla", "#4c1a48" }, { "tessa", "#4b2a86" }, { "rohail", "#5a1f0e" }, { "dev", "#1b3fb8" }, { "idris", "#043022" }, { "zayn", "#0a1f66" }, { "callum", "#6b3f14" }, { "storm", "#08090a" }, { "kwame", "#0e1214" }, { "tobias", "#14171b" }, { "grace", "#5c1030" }, { "owen", "#0a1230" }, { "bilal", "#333a16" }, { "nuwan", "#2f1068" }, { "sameer", "#141011" }, { "mira", "#33257a" }, { "kiran", "#38081a" }, { "mystic", "#170633" },
		};

		private static Material Mat(string id, string part)
		{
			if (part.StartsWith("LowEye")) part = "Eye";
			string dir = Root + id + "/";
			if ((part == "Gloves" || part == "Pads") && File.Exists(dir + id + "_Gear.png")) part = "Gear"; // new kits: one picture for both
			string path = dir + id + "_" + part + ".mat";
			var m = AssetDatabase.LoadAssetAtPath<Material>(path);
			if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
			var map = AssetDatabase.LoadAssetAtPath<Texture2D>(dir + id + "_" + part + ".png");
			var bump = AssetDatabase.LoadAssetAtPath<Texture2D>(dir + id + "_" + part + "_normal.png");
			m.SetTexture("_BaseMap", map);
			if (map == null && Plain.TryGetValue(part, out var plain)) m.SetColor("_BaseColor", plain.gamma);
			if (map == null && part == "Band" && Band.TryGetValue(id, out var hex) && ColorUtility.TryParseHtmlString(hex, out var dark)) m.SetColor("_BaseColor", dark);
			else if (map == null && !Plain.ContainsKey(part)) Debug.LogWarning($"[PlayerBody] {id}: no texture for {part}");
			if (bump != null) { m.SetTexture("_BumpMap", bump); m.EnableKeyword("_NORMALMAP"); }
			m.SetFloat("_Metallic", 0f);
			m.SetFloat("_Smoothness", part == "Eye" ? 0.85f : part == "Skin" ? 0.34f : part == "Shoes" ? 0.35f : part == "Teeth" || part == "Tongue" ? 0.6f : part == "Hair" || part == "Beard" ? 0.18f : 0.12f);
			if (part == "Hair" || part == "Beard")
			{
				m.SetFloat("_AlphaClip", 1f); m.SetFloat("_Cutoff", 0.4f); m.SetFloat("_Cull", 0f);
				m.EnableKeyword("_ALPHATEST_ON"); m.SetOverrideTag("RenderType", "TransparentCutout");
				m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.AlphaTest;
			}
			EditorUtility.SetDirty(m);
			return m;
		}

		/// <summary>Materials by mesh name ([Id]_[Part] or [Id]_[Part]_LOD1), and a switch to the light meshes at a distance.</summary>
		private static void Dress(string id, GameObject go)
		{
			var near = new List<Renderer>(); var far = new List<Renderer>();
			foreach (var r in go.GetComponentsInChildren<Renderer>(true))
			{
				var p = r.name.Split('_');
				r.sharedMaterial = Mat(id, p.Length > 1 ? p[1] : r.name);
				(r.name.EndsWith("_LOD1") ? far : near).Add(r);
				if (r is SkinnedMeshRenderer s) { s.quality = r.name.EndsWith("_LOD1") ? SkinQuality.Bone2 : SkinQuality.Bone4; s.updateWhenOffscreen = false; }
			}
			if (far.Count == 0) return;
			var g = go.GetComponent<LODGroup>();
			if (g == null) g = go.AddComponent<LODGroup>();
			g.SetLODs(new[] { new LOD(0.22f, near.ToArray()), new LOD(0.004f, far.ToArray()) });
			g.RecalculateBounds();
		}

		private static void BuildBatter(string id)
		{
			var model = AssetDatabase.LoadAssetAtPath<GameObject>(Root + id + "/" + id + ".fbx");
			if (model == null) { Debug.LogError($"[PlayerBody] {id}: no model"); return; }
			var go = (GameObject)Object.Instantiate(model);
			Dress(id, go);
			var rig = go.AddComponent<Batting.BatsmanRig>();
			rig.clipInfo = BatsmanImporter.ClipInfo;
			var anim = go.GetComponent<Animation>();
			if (anim == null) anim = go.AddComponent<Animation>();
			anim.playAutomatically = false;
			anim.cullingType = AnimationCullingType.AlwaysAnimate;
			BatsmanImporter.AddClips(anim);
			go.name = "bat_" + id;
			PrefabUtility.SaveAsPrefabAsset(go, "Assets/Resources/Players/bat_" + id + ".prefab");
			Debug.Log($"[PlayerBody] batter {id}: {anim.GetClipCount()} clips");
			Object.DestroyImmediate(go);
		}

		private static void Build(string id, string style, string prefab)
		{
			var model = AssetDatabase.LoadAssetAtPath<GameObject>(Root + id + "/" + id + ".fbx");
			var old = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Prefab/BOWLERS/" + style + ".prefab");
			var avatar = AssetDatabase.LoadAllAssetsAtPath(Root + id + "/" + id + ".fbx").OfType<Avatar>().FirstOrDefault();
			if (model == null || old == null || avatar == null || !avatar.isHuman) { Debug.LogError($"[PlayerBody] {id}: model, base prefab or humanoid avatar missing"); return; }
			var go = (GameObject)Object.Instantiate(old);
			var body = (GameObject)Object.Instantiate(model, go.transform);
			body.transform.localPosition = Vector3.zero; body.transform.localRotation = Quaternion.identity; body.transform.localScale = Vector3.one;

			var bones = new Dictionary<string, Transform>();
			foreach (var t in body.GetComponentsInChildren<Transform>(true)) bones[t.name] = t;
			var gone = go.transform.Cast<Transform>().Where(t => t != body.transform && (t.name == "Armature" || t.GetComponentInChildren<SkinnedMeshRenderer>(true) != null)).ToList();
			var swap = new Dictionary<Object, Object>();
			foreach (var g in gone)
			foreach (var t in g.GetComponentsInChildren<Transform>(true).ToArray())
			{
				if (t == null) continue;
				if (bones.TryGetValue(t.name, out var n)) { swap[t] = n; swap[t.gameObject] = n.gameObject; continue; }
				bool helper = t.GetComponent<SkinnedMeshRenderer>() == null && !t.name.Contains("_end") && !t.name.Contains("_End") && t.parent != null && bones.ContainsKey(t.parent.name);
				if (!helper) continue;
				Debug.Log($"[PlayerBody] {id}: kept {t.name} on {t.parent.name}");
				t.SetParent(bones[t.parent.name], false);
			}
			// the new skeleton goes straight under the root, as in the old prefab
			foreach (var c in body.transform.Cast<Transform>().ToArray()) c.SetParent(go.transform, false);
			Object.DestroyImmediate(body);
			foreach (var mb in go.GetComponentsInChildren<MonoBehaviour>(true))
			{
				var so = new SerializedObject(mb); var p = so.GetIterator();
				while (p.Next(true))
					if (p.propertyType == SerializedPropertyType.ObjectReference && p.objectReferenceValue != null && swap.TryGetValue(p.objectReferenceValue, out var to)) p.objectReferenceValue = to;
				so.ApplyModifiedPropertiesWithoutUndo();
			}
			foreach (var g in gone) Object.DestroyImmediate(g.gameObject);
			Dress(id, go);
			go.GetComponent<Animator>().avatar = avatar;
			go.name = prefab;
			PrefabUtility.SaveAsPrefabAsset(go, Out + prefab + ".prefab");
			Debug.Log($"[PlayerBody] {id}: {string.Join(", ", go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Select(r => r.name + " " + r.sharedMesh.triangles.Length / 3))}");
			Object.DestroyImmediate(go);
		}
	}
}
