using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Makes the delivered ball readable on screen: a short, faint motion streak (like the persistence of a
	/// fast ball on a broadcast camera) that fades within ~0.1 s. The ball itself keeps its real size.
	/// </summary>
	public static class BallVisuals
	{
		private static Material trailMaterial;

		public static void Apply(GameObject ball)
		{
			if (ball == null) return;
			var trail = ball.GetComponent<TrailRenderer>();
			if (trail == null) trail = ball.AddComponent<TrailRenderer>();

			float radius = 0.036f;
			var col = ball.GetComponent<SphereCollider>();
			if (col != null) radius = col.radius * Mathf.Abs(ball.transform.lossyScale.x);
			var rend = ball.GetComponentInChildren<Renderer>();
			if (rend != null && !(rend is TrailRenderer)) radius = Mathf.Max(0.02f, rend.bounds.extents.x);

			trail.time = 0.085f;
			trail.minVertexDistance = 0.04f;
			trail.widthMultiplier = radius * 1.7f;
			trail.widthCurve = new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(1f, 0.1f));
			var g = new Gradient();
			g.SetKeys(
				new[] { new GradientColorKey(new Color(1f, 0.93f, 0.88f), 0f), new GradientColorKey(new Color(1f, 0.85f, 0.8f), 1f) },
				new[] { new GradientAlphaKey(0.55f, 0f), new GradientAlphaKey(0f, 1f) });
			trail.colorGradient = g;
			trail.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
			trail.receiveShadows = false;
			trail.numCapVertices = 2;
			trail.sharedMaterial = TrailMaterial();
			trail.Clear();
			trail.emitting = true;
		}

		private static Material TrailMaterial()
		{
			if (trailMaterial != null) return trailMaterial;
			Shader s = Shader.Find("Universal Render Pipeline/Particles/Unlit");
			if (s == null) s = Shader.Find("Sprites/Default");
			trailMaterial = new Material(s) { name = "Ball Trail (runtime)" };
			if (trailMaterial.HasProperty("_Surface"))
			{
				// URP particles: transparent, additive-ish blend
				trailMaterial.SetFloat("_Surface", 1f);
				trailMaterial.SetFloat("_Blend", 0f);
				trailMaterial.SetOverrideTag("RenderType", "Transparent");
				trailMaterial.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
				trailMaterial.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
				trailMaterial.SetInt("_ZWrite", 0);
				trailMaterial.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
				trailMaterial.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
			}
			trailMaterial.color = Color.white;
			return trailMaterial;
		}
	}
}
