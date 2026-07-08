import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { Github } from "lucide-react";
export default function Login() {
    return (_jsx("div", { className: "min-h-screen flex items-center justify-center", children: _jsxs("div", { className: "glass rounded-2xl p-10 max-w-md text-center space-y-6", children: [_jsx("h1", { className: "text-3xl font-bold bg-gradient-accent bg-clip-text text-transparent", children: "GitSense AI" }), _jsx("p", { className: "text-gray-400", children: "Analyze, organize, secure, and level up your GitHub profile with AI." }), _jsxs("a", { href: "/api/v1/auth/github/login", className: "inline-flex items-center gap-2 bg-white text-black rounded-lg px-6 py-3 font-medium hover:opacity-90 transition", children: [_jsx(Github, { className: "w-5 h-5" }), "Continue with GitHub"] })] }) }));
}
