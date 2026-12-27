using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>Imports bats and balls from Tools/Blender (gear/tex, out/gear) into Resources/Gear, with a menu picture per bat.</summary>
	public class GearInstaller : AssetPostprocessor
	{
		private const string Root = "Assets/MODELS/Gear/", Out = "Assets/Resources/Gear/";

		private void OnPreprocessModel()
		{
			if (!assetPath.StartsWith(Root)) return;
			var mi = (ModelImporter)assetImporter;
			mi.importAnimation = mi.importCameras = mi.importLights = false;
			mi.animationType = ModelImporterAnimationType.None;
			mi.materialImportMode = ModelImporterMaterialImportMode.None;
			mi.importTangents = ModelImporterTangents.CalculateMikk;
		}

		private void OnPreprocessTexture()
		{
			bool icon = assetPath.StartsWith(Out);
			if (!assetPath.StartsWith(Root) && !icon) return;
			var ti = (TextureImporter)assetImporter;
			ti.textureType = assetPath.EndsWith("_normal.png") ? TextureImporterType.NormalMap : TextureImporterType.Default;
			ti.alphaIsTransparency = icon;
			ti.mipmapEnabled = !icon;
			ti.maxTextureSize = icon ? 512 : 1024;
			ti.anisoLevel = 4;
			foreach (var p in new[] { "Android", "iPhone" })
			{
				var s = ti.GetPlatformTextureSettings(p);
				s.overridden = true; s.maxTextureSize = ti.maxTextureSize; s.format = TextureImporterFormat.ASTC_6x6;
				ti.SetPlatformTextureSettings(s);
			}
		}

		[MenuItem("Cricket Game/Players/Import Bats and Balls")]
		public static void Import()
		{
			Directory.CreateDirectory(Root); Directory.CreateDirectory(Out);
			foreach (var f in new[] { "Bat.fbx", "Ball.fbx" }) File.Copy("Tools/Blender/out/gear/" + f, Root + f, true);
			foreach (var f in Directory.GetFiles("Tools/Blender/gear/tex_phone", "*.png")) File.Copy(f, Root + Path.GetFileName(f), true); // made by pack_phone.py
			AssetDatabase.Refresh();
			foreach (var f in Directory.GetFiles(Root, "*_normal.png").Select(p => Path.GetFileName(p).Replace("_normal.png", "")))
			{
				bool bat = f.StartsWith("bat_");
				string path = Out + (bat ? "Bat_" : "Ball_") + f.Substring(bat ? 4 : 5) + ".mat";
				var m = AssetDatabase.LoadAssetAtPath<Material>(path);
				if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
				m.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>(Root + f + ".png"));
				m.SetTexture("_BumpMap", AssetDatabase.LoadAssetAtPath<Texture2D>(Root + f + "_normal.png"));
				m.EnableKeyword("_NORMALMAP");
				m.SetFloat("_SmoothnessTextureChannel", 1f); m.EnableKeyword("_SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A");
				m.SetFloat("_Smoothness", 1f); m.SetFloat("_Metallic", 0f);
				EditorUtility.SetDirty(m);
			}
			foreach (var n in new[] { "Bat", "Ball" })
			{
				var root = new GameObject(n);
				var body = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Root + n + ".fbx"), root.transform);
				var mat = AssetDatabase.LoadAssetAtPath<Material>(Out + n + (n == "Bat" ? "_club" : "_red") + ".mat");
				foreach (var r in body.GetComponentsInChildren<Renderer>()) r.sharedMaterial = mat;
				PrefabUtility.SaveAsPrefabAsset(root, Out + n + ".prefab");
				Object.DestroyImmediate(root);
			}
			AssetDatabase.SaveAssets();
			foreach (var m in Directory.GetFiles(Out, "Bat_*.mat")) Icon(Path.GetFileNameWithoutExtension(m));
			AssetDatabase.Refresh();
			Debug.Log("[Gear] imported " + Directory.GetFiles(Out, "*.mat").Length + " looks");
		}

		private static void Icon(string look)
		{
			var pr = new PreviewRenderUtility();
			var go = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Out + "Bat.prefab"));
			foreach (var r in go.GetComponentsInChildren<Renderer>()) r.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(Out + look + ".mat");
			pr.AddSingleGO(go);
			go.transform.rotation = Quaternion.Euler(0f, 0f, -28f) * Quaternion.Euler(0f, 180f + 22f, 0f);
			pr.camera.transform.position = new Vector3(0.17f, 0.32f, -4f); pr.camera.transform.rotation = Quaternion.identity;
			pr.camera.fieldOfView = 6.6f; pr.camera.nearClipPlane = 0.1f; pr.camera.farClipPlane = 10f;
			pr.camera.clearFlags = CameraClearFlags.SolidColor; pr.camera.backgroundColor = new Color(0.10f, 0.13f, 0.19f, 1f);
			pr.lights[0].intensity = 1.5f; pr.lights[0].transform.rotation = Quaternion.Euler(35f, 35f, 0f);
			pr.lights[1].intensity = 0.8f; pr.lights[1].transform.rotation = Quaternion.Euler(10f, -50f, 0f);
			pr.ambientColor = new Color(0.35f, 0.37f, 0.4f);
			pr.BeginStaticPreview(new Rect(0, 0, 512, 512));
			pr.Render(true);
			var t = pr.EndStaticPreview();
			File.WriteAllBytes(Out + look + "_icon.png", t.EncodeToPNG());
			pr.Cleanup();
		}
	}
}
