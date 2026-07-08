import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: number | string;
  icon: LucideIcon;
  accent?: "blue" | "purple" | "green";
}

const accentMap = {
  blue: "text-accent",
  purple: "text-accent-purple",
  green: "text-accent-green",
};

export function StatCard({ label, value, icon: Icon, accent = "blue" }: StatCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-xl p-5 flex items-center justify-between"
    >
      <div>
        <p className="text-sm text-gray-400">{label}</p>
        <p className="text-2xl font-semibold mt-1">{value}</p>
      </div>
      <Icon className={`w-8 h-8 ${accentMap[accent]}`} />
    </motion.div>
  );
}
