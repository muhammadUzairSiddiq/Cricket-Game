using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>The seam turning in the air, and a puff of dust where the ball lands.</summary>
	public class BallLife : MonoBehaviour
	{
		private Transform look;
		private Vector3 axis = Vector3.right;
		private float rate;

		/// <summary>Turns the seam with the ball's own spin (radians a second), slowed down to what an eye can still see.</summary>
		public static void Turn(GameObject ball, Vector3 spin)
		{
			if (ball == null) return;
			var b = ball.GetComponent<BallLife>(); if (b == null) b = ball.AddComponent<BallLife>();
			b.look = ball.transform.Find("Ball (own)"); if (b.look == null) b.look = ball.transform;
			b.axis = spin.sqrMagnitude > 0.01f ? spin.normalized : Vector3.right;
			b.rate = Mathf.Min(1500f, spin.magnitude * 7.5f);
		}

		private void LateUpdate() { if (look != null) look.Rotate(axis, rate * Time.deltaTime, Space.World); }

		private static ParticleSystem dust;
		public static void Dust(Vector3 at, Vector3 travel, float strength, Color color)
		{
			if (dust == null)
			{
				var go = new GameObject("Dust"); dust = go.AddComponent<ParticleSystem>();
				dust.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
				var m = dust.main; m.playOnAwake = false; m.loop = false; m.simulationSpace = ParticleSystemSimulationSpace.World; m.maxParticles = 80; m.gravityModifier = 0.12f;
				var e = dust.emission; e.enabled = false;
				var s = dust.shape; s.enabled = false;
				var size = dust.sizeOverLifetime; size.enabled = true; size.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 0.35f), new Keyframe(1f, 1f)));
				var fade = dust.colorOverLifetime; fade.enabled = true;
				var g = new Gradient(); g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0f, 1f) }); fade.color = g;
				var r = go.GetComponent<ParticleSystemRenderer>();
				var mat = new Material(Shader.Find("Sprites/Default")); mat.mainTexture = Puff(); r.sharedMaterial = mat; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
			}
			int n = Mathf.RoundToInt(Mathf.Lerp(6f, 16f, strength));
			for (int i = 0; i < n; i++)
			{
				var p = new ParticleSystem.EmitParams
				{
					position = at + new Vector3(Random.Range(-0.03f, 0.03f), 0.01f, Random.Range(-0.03f, 0.03f)),
					velocity = travel.normalized * Random.Range(0.3f, 1.5f) + new Vector3(Random.Range(-0.4f, 0.4f), Random.Range(0.3f, 1.1f), Random.Range(-0.4f, 0.4f)) * (0.5f + strength * 0.5f),
					startLifetime = Random.Range(0.35f, 0.8f), startSize = Random.Range(0.10f, 0.26f) * (0.6f + strength * 0.5f),
					startColor = new Color(color.r, color.g, color.b, Random.Range(0.10f, 0.26f)), rotation = Random.Range(0f, 360f)
				};
				dust.Emit(p, 1);
			}
		}

		private static Texture2D Puff()
		{
			const int n = 32; var t = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp };
			for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) { float d = new Vector2(x - 15.5f, y - 15.5f).magnitude / 15.5f; t.SetPixel(x, y, new Color(1, 1, 1, Mathf.Pow(Mathf.Clamp01(1f - d), 1.6f))); }
			t.Apply(); return t;
		}
	}
}
