import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { cn } from "../../lib/utils";

interface PageWrapperProps {
  children: ReactNode;
  className?: string;
}

/**
 * Fades every page in on mount/unmount. All route pages must be
 * wrapped in this per skills/FRONTEND.md UI rules.
 */
export function PageWrapper({ children, className = "" }: PageWrapperProps) {
  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 20 }}
      transition={{ duration: 0.3 }}
      className={cn("min-h-screen", className)}
    >
      {children}
    </motion.div>
  );
}
