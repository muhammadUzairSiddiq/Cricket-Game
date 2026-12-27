using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Makes the delivered ball readable on screen: the red leather ball with a very short, barely visible
	/// blur behind it, like a fast ball on a broadcast camera. The ball itself keeps its real size.
	/// </summary>
	public static class BallVisuals
	{
		/// <summary>Seconds of blur behind the ball.</summary>
		public const float BlurTime = 0.03f;
		private static Material trailMaterial;

		public static void Apply(GameObject ball)
		{
			if (ball == null) return;
			CricketGame.Batting.GearLook.Ball(ball);
			var trail = ball.GetComponent<TrailRenderer>();
			if (trail == null) trail = ball.AddComponent<TrailRenderer>();

			float radius = 0.036f;
			var col = ball.GetComponent<SphereCollider>();
			if (col != null) radius = col.radius * Mathf.Abs(ball.transform.lossyScale.x);
			var rend = ball.GetComponentInChildren<Renderer>();
			if (rend != null && !(rend is TrailRenderer)) radius = Mathf.Max(0.02f, rend.bounds.extents.x);

			trail.time = BlurTime;
			trail.minVertexDistance = 0.02f;
			trail.widthMultiplier = radius * 1.5f;
			trail.widthCurve = new AnimationCurve(new Keyframe(0f, 1f), new Keyframe(1f, 0.1f));
			var g = new Gradient();
			g.SetKeys(
				new[] { new GradientColorKey(new Color(0.50f, 0.07f, 0.06f), 0f), new GradientColorKey(new Color(0.45f, 0.10f, 0.09f), 1f) },
				new[] { new GradientAlphaKey(0.22f, 0f), new GradientAlphaKey(0f, 1f) });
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
