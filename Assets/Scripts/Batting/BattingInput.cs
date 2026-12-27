using UnityEngine;
using UnityEngine.EventSystems;

namespace CricketGame.Batting
{
	/// <summary>
	/// One-thumb batting. Before the ball is released a sideways drag moves the batter. After release a swipe
	/// plays the shot in its direction and a short tap (or the DEFEND button) blocks. The ball is kept on the ground
	/// unless the LOFT button is on; then a longer swipe hits it higher.
	/// </summary>
	public class BattingInput
	{
		/// <summary>Automated tests can stand in for the finger: pressed or not, and where (pixels).</summary>
		public static System.Func<(bool held, Vector2 position)> TestPointer;

		/// <summary>True where a press belongs to a button, not to the bat (pixels). Set by the match screen.</summary>
		public System.Func<Vector2, bool> OnButton;
		/// <summary>The LOFT button: hit in the air. Off = along the ground.</summary>
		public bool Lofted;

		private bool down, loftNow, defend;
		private int finger;
		private Vector2 start, last;
		private float downTime, shiftAtDown;
		private bool live, fired;

		/// <summary>Sideways position asked for, metres to the right of the screen.</summary>
		public float ScreenShift { get; private set; }
		public bool Fired => fired;
		public Vector2 Swipe { get; private set; }  // share of the phone's long side
		public bool Tap { get; private set; }

		public void NewBall() { live = fired = Tap = defend = false; Swipe = Vector2.zero; ScreenShift = 0f; down = false; }

		public void BallReleased() { live = true; start = last; downTime = Time.unscaledTime; }

		/// <summary>The DEFEND button: block this ball now.</summary>
		public void Defend() { if (live && !fired) defend = true; }

		/// <summary>Call every frame. Returns true on the frame the shot is played.</summary>
		public bool Poll()
		{
			if (defend) { defend = false; fired = Tap = true; loftNow = false; return true; }
			bool held = Read(out Vector2 p);
			if (TestPointer != null) (held, p) = TestPointer();
			bool shot = false;
			float h = Mathf.Max(1, Screen.height, Screen.width); // the long side, so a swipe is the same length however the phone is held

			if (held && !down)
			{
				if (OnButton != null && OnButton(p)) return false;
				if (TestPointer == null && EventSystem.current != null && EventSystem.current.IsPointerOverGameObject(Input.touchCount > 0 ? finger : -1)) return false;
				down = true; start = last = p; downTime = Time.unscaledTime; shiftAtDown = ScreenShift;
			}
			else if (held)
			{
				last = p;
				Vector2 d = (p - start) / h;
				if (!live) ScreenShift = Mathf.Clamp(shiftAtDown + d.x * 3.2f, -0.55f, 0.55f);
				else if (!fired && d.magnitude > 0.04f) { fired = true; shot = true; Swipe = d; loftNow = Lofted; }
				else if (fired) { if (d.magnitude > Swipe.magnitude) Swipe = Swipe.normalized * d.magnitude; } // direction is fixed, loft can still grow
			}
			else if (down)
			{
				down = false;
				if (live && !fired && Time.unscaledTime - downTime < 0.35f) { fired = true; Tap = true; shot = true; loftNow = false; }
			}
			return shot;
		}

		/// <summary>The finger that bats: the one already swiping, else the first that is not on a button.</summary>
		private bool Read(out Vector2 p)
		{
			p = Input.mousePosition;
			if (Input.touchCount == 0) return Input.GetMouseButton(0);
			for (int i = 0; i < Input.touchCount; i++)
			{
				var t = Input.GetTouch(i);
				if (down ? t.fingerId != finger : OnButton != null && OnButton(t.position)) continue;
				finger = t.fingerId; p = t.position;
				return true;
			}
			p = last;
			return false;
		}

		/// <summary>0 = along the ground. Lofted: 0.5 for a short swipe .. 1 for a long one.</summary>
		public float Loft => loftNow ? Mathf.Lerp(0.5f, 1f, Mathf.InverseLerp(0.06f, 0.24f, Swipe.magnitude)) : 0f;
		/// <summary>Degrees clockwise from straight up the screen.</summary>
		public float ScreenAngle => Mathf.Atan2(Swipe.x, Swipe.y) * Mathf.Rad2Deg;
	}
}
