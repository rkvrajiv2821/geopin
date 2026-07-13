import { motion } from "framer-motion";
import { forwardRef } from "react";
import type { InputHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

// Omit the event handlers whose native DOM types collide with
// framer-motion's own (onAnimationStart, onDrag*) so this can be
// spread onto motion.input.
type NativeInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "onAnimationStart" | "onAnimationEnd" | "onDrag" | "onDragStart" | "onDragEnd"
>;

interface AnimatedInputProps extends NativeInputProps {
  label?: string;
  error?: string;
}

/**
 * Standard animated text input. Use for all form inputs per
 * skills/FRONTEND.md UI rules.
 */
export const AnimatedInput = forwardRef<HTMLInputElement, AnimatedInputProps>(
  ({ label, error, className = "", ...props }, ref) => (
    <div>
      {label && (
        <label className="block text-sm font-medium mb-1">{label}</label>
      )}
      <motion.input
        ref={ref}
        whileFocus={{ scale: 1.01 }}
        className={cn(
          "w-full px-4 py-3 rounded-xl border-2 bg-white/5 outline-none transition-colors",
          error
            ? "border-red-500"
            : "border-gray-200/40 focus:border-brand-500",
          className
        )}
        {...props}
      />
      {error && <p className="text-red-500 text-sm mt-1">{error}</p>}
    </div>
  )
);

AnimatedInput.displayName = "AnimatedInput";
