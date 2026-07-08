import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { motion } from "framer-motion";
const accentMap = {
    blue: "text-accent",
    purple: "text-accent-purple",
    green: "text-accent-green",
};
export function StatCard({ label, value, icon: Icon, accent = "blue" }) {
    return (_jsxs(motion.div, { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, className: "glass rounded-xl p-5 flex items-center justify-between", children: [_jsxs("div", { children: [_jsx("p", { className: "text-sm text-gray-400", children: label }), _jsx("p", { className: "text-2xl font-semibold mt-1", children: value })] }), _jsx(Icon, { className: `w-8 h-8 ${accentMap[accent]}` })] }));
}
