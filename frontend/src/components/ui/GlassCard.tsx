import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { cn } from "../../lib/utils";

interface GlassCardProps {
  children: ReactNode;
  className?: string;
}

/**
 * Glassmorphism card container. Use for all card-style content.
 */
export function GlassCard({ children, className = "" }: GlassCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ scale: 1.02, y: -5 }}
      transition={{ duration: 0.2 }}
      className={cn(
        "p-6 rounded-2xl bg-white/10 backdrop-blur-lg border border-white/20 shadow-xl",
        className
      )}
    >
      {children}
    </motion.div>
  );
}
