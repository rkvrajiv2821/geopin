import { motion } from "framer-motion";
import type { ButtonHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

// Omit the event handlers whose native DOM types collide with
// framer-motion's own (onAnimationStart, onDrag*) so this can be
// spread onto motion.button.
type GradientButtonProps = Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "onAnimationStart" | "onAnimationEnd" | "onDrag" | "onDragStart" | "onDragEnd"
>;

/**
 * Primary call-to-action button with a brand gradient. Use for all
 * primary actions per skills/FRONTEND.md UI rules.
 */
export function GradientButton({
  children,
  className = "",
  ...props
}: GradientButtonProps) {
  return (
    <motion.button
      whileHover={{ scale: 1.02, y: -2 }}
      whileTap={{ scale: 0.98 }}
      className={cn(
        "px-6 py-3 rounded-full font-semibold text-white bg-gradient-to-r from-brand-500 to-accent-500 hover:shadow-lg disabled:opacity-50 disabled:pointer-events-none transition-shadow",
        className
      )}
      {...props}
    >
      {children}
    </motion.button>
  );
}
