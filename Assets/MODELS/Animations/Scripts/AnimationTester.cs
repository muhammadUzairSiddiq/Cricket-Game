using System.Collections;
using System.Collections.Generic;
using UnityEngine;


namespace CricketBowlingAnimations
{
    public class AnimationTester : MonoBehaviour
    {

        // Settings
        [Header("Settings")]
        [SerializeField] private Animator animator;

        [SerializeField] private string animatorBowlingTriggerName;
        [SerializeField] private string animatorBowlingTypeName;

        [SerializeField] private BowlingAnimation bowlingAnimation;

        [SerializeField] private bool useRootMotion = true;

        /// <summary>
        /// Bowling Animation Enum has all the possible bowling types.
        /// </summary>
        public enum BowlingAnimation
        {
            LeftArmFastBowler,
            LeftArmMediumFastBowler,
            LeftArmOrthodoxSpinner,
            LeftArmWristSpinner,
            RightArmFastBowler,
            RightArmMediumFastBowler,
            RightArmLegSpinner,
            RightArmOffSpinner,
        }

        // original position storer.
        private Vector3 originalPosition;

        // Notes
        [Header("NOTE")]
        [TextArea]
        public string Note;


        // Awake
        private void Awake()
        {
            originalPosition = transform.position;
        }

        // Start - Update original position after spawn position changes
        private void Start()
        {
            UpdateOriginalPosition();
        }

        /// <summary>Bowling style of this bowler (arm + type).</summary>
        public BowlingAnimation Animation => bowlingAnimation;

        /// <summary>True while the bowling animation state is playing.</summary>
        public bool IsBowling => animator != null && animator.GetCurrentAnimatorStateInfo(0).IsName("Bowling");

        // Update is called once per frame
        void Update()
        {
            if (animator == null) return;

            // change root motion mode.
            if (animator.applyRootMotion != useRootMotion)
            {
                animator.applyRootMotion = useRootMotion;
            }

            // set the float in the animator correctly.
            animator.SetFloat(animatorBowlingTypeName, (int)bowlingAnimation + 1);

            // Legacy 'P' key. When a BowlingSession drives the game it handles the key itself
            // (only in the correct game state), so we skip it here to avoid bowling out of turn.
            if (!CricketGame.GameplayInputGate.ManagedBySession && Input.GetKeyDown(KeyCode.P))
            {
                TriggerBowling();
            }
        }

        /// <summary>
        /// Start the bowling run-up from the bowler's mark. Returns false if already bowling.
        /// </summary>
        public bool TriggerBowling()
        {
            if (animator == null || IsBowling) return false;

            // Reset the bowler to origin.
            transform.position = originalPosition;
            var polish = GetComponentInParent<CricketGame.Gameplay.BowlerAnimationPolish>();
            if (polish != null) polish.ToMark(); // a bowler with his own action has his own run-up length

            // set the trigger.
            animator.SetTrigger(animatorBowlingTriggerName);
            return true;
        }

        /// <summary>
        /// Update the original position to current position
        /// Called when spawn position changes (TAB key)
        /// </summary>
        public void UpdateOriginalPosition()
        {
            originalPosition = transform.position;
        }

        /// <summary>
        /// Get the current original position
        /// </summary>
        public Vector3 GetOriginalPosition()
        {
            return originalPosition;
        }
    }
}
