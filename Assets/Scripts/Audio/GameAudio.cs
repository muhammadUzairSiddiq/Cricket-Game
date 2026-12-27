using UnityEngine;
using CricketGame.Meta;

namespace CricketGame.Audio
{
	/// <summary>All sounds are synthesised at start-up, so there is nothing to license or import.</summary>
	public class GameAudio : MonoBehaviour
	{
		public static GameAudio Instance { get; private set; }

		private AudioSource sfx, crowd;
		private AudioClip bat, edge, stumps, click, cheer, groan, coin;
		private float crowdTarget = 0.10f;
		private const int Rate = 22050;

		private void Awake()
		{
			Instance = this;
			sfx = gameObject.AddComponent<AudioSource>();
			crowd = gameObject.AddComponent<AudioSource>();
			sfx.playOnAwake = crowd.playOnAwake = false;
			var r = new System.Random(7);
			bat = Make("bat", 0.16f, (t, n) => (n * 0.5f * Mathf.Exp(-t * 90f) + Mathf.Sin(t * 2f * Mathf.PI * 310f) * 0.8f * Mathf.Exp(-t * 38f)), r);
			edge = Make("edge", 0.08f, (t, n) => (n * 0.35f + Mathf.Sin(t * 2f * Mathf.PI * 1250f) * 0.4f) * Mathf.Exp(-t * 85f), r);
			stumps = Make("stumps", 0.5f, (t, n) => (n * 0.4f + Mathf.Sin(t * 2f * Mathf.PI * 520f) * 0.4f + Mathf.Sin(t * 2f * Mathf.PI * 790f) * 0.3f)
				* (Mathf.Exp(-t * 22f) + (t > 0.09f ? 0.5f * Mathf.Exp(-(t - 0.09f) * 26f) : 0f) + (t > 0.2f ? 0.3f * Mathf.Exp(-(t - 0.2f) * 26f) : 0f)), r);
			click = Make("click", 0.05f, (t, n) => Mathf.Sin(t * 2f * Mathf.PI * 880f) * 0.35f * Mathf.Exp(-t * 95f), r);
			coin = Make("coin", 0.35f, (t, n) => Mathf.Sin(t * 2f * Mathf.PI * (t < 0.08f ? 990f : 1320f)) * 0.3f * Mathf.Exp(-t * 9f), r);
			cheer = Crowd("cheer", 2.8f, t => Mathf.Min(1f, t * 7f) * Mathf.Exp(-Mathf.Max(0f, t - 0.8f) * 1.5f), 0.34f, r);
			groan = Crowd("groan", 1.6f, t => Mathf.Min(1f, t * 5f) * Mathf.Exp(-t * 2.2f), 0.13f, r);
			crowd.clip = Crowd("ambience", 5f, t => 0.8f + 0.2f * Mathf.Cos(t / 5f * 2f * Mathf.PI), 0.2f, r, true);
			crowd.loop = true;
			crowd.volume = 0f;
			crowd.Play();
		}

		private static AudioClip Make(string name, float len, System.Func<float, float, float> f, System.Random r)
		{
			int n = (int)(len * Rate);
			var d = new float[n];
			for (int i = 0; i < n; i++) d[i] = Mathf.Clamp(f((float)i / Rate, (float)r.NextDouble() * 2f - 1f), -1f, 1f);
			var c = AudioClip.Create(name, n, 1, Rate, false);
			c.SetData(d, 0);
			return c;
		}

		/// <summary>Band-limited noise with a slow wobble: a distant crowd.</summary>
		private static AudioClip Crowd(string name, float len, System.Func<float, float> env, float bright, System.Random r, bool loop = false)
		{
			int n = (int)(len * Rate);
			var d = new float[n];
			float low = 0f, high = 0f;
			for (int i = 0; i < n; i++)
			{
				float w = (float)r.NextDouble() * 2f - 1f;
				low += (w - low) * bright; high += (low - high) * 0.03f;
				d[i] = (low - high) * env((float)i / Rate) * 0.9f;
			}
			if (loop) // cross-fade the seam
			{
				int k = Rate / 4;
				for (int i = 0; i < k; i++) { float a = (float)i / k; d[i] = d[i] * a + d[n - k + i] * (1f - a); }
				System.Array.Resize(ref d, n - k);
			}
			var c = AudioClip.Create(name, d.Length, 1, Rate, false);
			c.SetData(d, 0);
			return c;
		}

		private void Update()
		{
			float target = SaveSystem.Data.Sound ? crowdTarget : 0f;
			crowd.volume = Mathf.MoveTowards(crowd.volume, target, Time.unscaledDeltaTime * 0.25f);
		}

		public static void CrowdLevel(float v) { if (Instance != null) Instance.crowdTarget = v; CricketGame.Gameplay.StadiumDirector.Tension(v); }
		private static void Play(AudioClip c, float v) { if (Instance != null && SaveSystem.Data.Sound) Instance.sfx.PlayOneShot(c, v); }
		public static void Bat(float power) { if (Instance != null) Play(Instance.bat, Mathf.Lerp(0.45f, 1f, power)); }
		public static void Edge() { if (Instance != null) Play(Instance.edge, 0.8f); }
		public static void Stumps() { if (Instance != null) Play(Instance.stumps, 0.9f); }
		public static void Click() { if (Instance != null) Play(Instance.click, 0.6f); }
		public static void Coin() { if (Instance != null) Play(Instance.coin, 0.7f); }
		public static void Cheer(float v = 1f) { if (Instance != null) Play(Instance.cheer, v); }
		public static void Groan() { if (Instance != null) Play(Instance.groan, 0.8f); }

		public static void Vibrate()
		{
#if UNITY_ANDROID || UNITY_IOS
			if (SaveSystem.Data.Vibrate) Handheld.Vibrate();
#endif
		}
	}
}
