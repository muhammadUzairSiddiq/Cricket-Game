using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using CricketGame.Gameplay;

namespace CricketGame.UI
{
	/// <summary>
	/// Head-and-shoulders portraits of the bowler characters, rendered from their own 3D models at
	/// runtime (so they always match what is on the field). Each prefab is rendered once, off-screen,
	/// on a private layer, into a small RenderTexture that the HUD shows as an icon.
	/// </summary>
	public static class BowlerPortraits
	{
		private const int PortraitLayer = 31;
		private const int Size = 256;
		private static readonly Vector3 StudioPos = new Vector3(0f, -400f, 0f);
		private static readonly Dictionary<string, RenderTexture> cache = new Dictionary<string, RenderTexture>();

		/// <summary>Portrait for a bowler prefab (or instance), keyed by prefab name. Null if it cannot be rendered.</summary>
		public static Texture Get(GameObject bowler)
		{
			if (bowler == null) return null;
			string key = bowler.name.Replace("(Clone)", "").Trim();
			if (cache.TryGetValue(key, out var rt) && rt != null && rt.IsCreated()) return rt;
			rt = Render(bowler);
			if (rt != null) cache[key] = rt;
			return rt;
		}

		/// <summary>Portrait for a bowler already rendered (by prefab name), else null.</summary>
		public static Texture Get(string key)
		{
			return !string.IsNullOrEmpty(key) && cache.TryGetValue(key, out var rt) && rt != null && rt.IsCreated() ? rt : null;
		}

		private static RenderTexture Render(GameObject source)
		{
			// Instantiate under an inactive holder so none of the bowler's gameplay scripts wake up
			var holder = new GameObject("PortraitHolder");
			holder.SetActive(false);
			GameObject model = Object.Instantiate(source, holder.transform);
			foreach (var mb in model.GetComponentsInChildren<MonoBehaviour>(true)) Object.DestroyImmediate(mb);
			foreach (var c in model.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
			foreach (var rb in model.GetComponentsInChildren<Rigidbody>(true)) Object.DestroyImmediate(rb);
			foreach (var a in model.GetComponentsInChildren<AudioSource>(true)) Object.DestroyImmediate(a);
			foreach (var cam in model.GetComponentsInChildren<Camera>(true)) Object.DestroyImmediate(cam.gameObject);
			SetLayer(model.transform, PortraitLayer);

			model.transform.SetParent(null, false);
			model.transform.SetPositionAndRotation(StudioPos, Quaternion.identity);
			model.transform.localScale = source.transform.lossyScale;
			Object.Destroy(holder);

			GameObject camGo = null, lightGo = null;
			RenderTexture rt = null;
			try
			{
				Animator anim = model.GetComponentInChildren<Animator>(true);
				Transform head = null, neck = null, chest = null;
				Vector3 faceDir = model.transform.forward;
				if (anim != null)
				{
					anim.applyRootMotion = false;
					anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
					anim.Update(0f);
					anim.Update(0.4f); // settle into the idle pose
					if (anim.isHuman)
					{
						head = anim.GetBoneTransform(HumanBodyBones.Head);
						neck = anim.GetBoneTransform(HumanBodyBones.Neck);
						chest = anim.GetBoneTransform(HumanBodyBones.UpperChest);
						if (chest == null) chest = anim.GetBoneTransform(HumanBodyBones.Chest);
						Transform l = anim.GetBoneTransform(HumanBodyBones.LeftUpperArm);
						Transform r = anim.GetBoneTransform(HumanBodyBones.RightUpperArm);
						if (l != null && r != null)
						{
							Vector3 right = r.position - l.position;
							right.y = 0f;
							if (right.sqrMagnitude > 1e-4f) faceDir = Vector3.Cross(right.normalized, Vector3.up);
						}
					}
				}

				if (head == null)
				{
					var legacy = model.GetComponentInChildren<Animation>(true);
					var stance = legacy != null ? legacy.GetClip("Idle_Stance") : null;
					if (stance != null) stance.SampleAnimation(legacy.gameObject, 0f);
					foreach (var t in model.GetComponentsInChildren<Transform>(true))
					{
						if (t.name == "Head") head = t;
						else if (t.name == "Neck") neck = t;
						else if (t.name == "Spine2") chest = t;
					}
				}

				Vector3 headPos;
				float height;
				if (head != null)
				{
					headPos = head.position;
					height = Mathf.Max(0.5f, headPos.y - model.transform.position.y);
				}
				else
				{
					Bounds b = Bounds(model);
					headPos = new Vector3(b.center.x, b.max.y - b.size.y * 0.08f, b.center.z);
					height = b.size.y;
				}
				float k = height / 1.6f; // scale everything from a ~1.75 m character
				Vector3 lowerFocus = chest != null ? chest.position : (neck != null ? neck.position : headPos - Vector3.up * 0.3f * k);
				Vector3 focus = Vector3.Lerp(headPos, lowerFocus, 0.38f) + Vector3.up * 0.04f * k;
				faceDir.y = 0f;
				faceDir.Normalize();
				Vector3 side = Vector3.Cross(Vector3.up, faceDir);

				// Slight three-quarter angle, a touch above eye level: a broadcast player-card look
				Vector3 camDir = (faceDir + side * 0.32f + Vector3.up * 0.06f).normalized;

				camGo = new GameObject("PortraitCamera");
				var camera = camGo.AddComponent<Camera>();
				camera.enabled = false;
				camera.cullingMask = 1 << PortraitLayer;
				camera.clearFlags = CameraClearFlags.SolidColor;
				camera.backgroundColor = new Color(0.07f, 0.11f, 0.19f, 1f);
				camera.fieldOfView = 24f;
				camera.nearClipPlane = 0.05f;
				camera.farClipPlane = 20f;
				camera.transform.position = focus + camDir * (1.45f * k);
				camera.transform.LookAt(focus);
				var data = camGo.AddComponent<UniversalAdditionalCameraData>();
				data.renderPostProcessing = false;
				data.renderShadows = false;
				data.antialiasing = AntialiasingMode.None;

				// Key light from the camera side, so every portrait is lit the same way whatever the sun does
				lightGo = new GameObject("PortraitKeyLight");
				var key = lightGo.AddComponent<Light>();
				key.type = LightType.Directional;
				key.intensity = 1.1f;
				key.color = new Color(1f, 0.97f, 0.92f);
				key.cullingMask = 1 << PortraitLayer;
				key.shadows = LightShadows.None;
				lightGo.transform.rotation = Quaternion.LookRotation(-(camDir + side * 0.5f + Vector3.up * 0.6f).normalized);

				rt = new RenderTexture(Size, Size, 24, RenderTextureFormat.ARGB32) { name = "Portrait " + source.name, antiAliasing = 4 };
				rt.Create();
				camera.targetTexture = rt;
				camera.Render();
				camera.targetTexture = null;
			}
			catch (System.Exception e)
			{
				Debug.LogWarning($"[BowlerPortraits] Could not render {source.name}: {e.Message}");
				if (rt != null) { rt.Release(); Object.Destroy(rt); rt = null; }
			}
			finally
			{
				if (camGo != null) Object.DestroyImmediate(camGo);
				if (lightGo != null) Object.DestroyImmediate(lightGo);
				Object.DestroyImmediate(model);
			}
			return rt;
		}

		private static Bounds Bounds(GameObject go)
		{
			var rs = go.GetComponentsInChildren<Renderer>();
			if (rs.Length == 0) return new Bounds(go.transform.position + Vector3.up, Vector3.one * 2f);
			Bounds b = rs[0].bounds;
			for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
			return b;
		}

		private static void SetLayer(Transform t, int layer)
		{
			t.gameObject.layer = layer;
			for (int i = 0; i < t.childCount; i++) SetLayer(t.GetChild(i), layer);
		}
	}
}
