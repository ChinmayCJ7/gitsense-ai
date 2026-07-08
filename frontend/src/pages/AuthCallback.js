import { jsx as _jsx } from "react/jsx-runtime";
import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuthStore } from "../stores/authStore";
export default function AuthCallback() {
    const [params] = useSearchParams();
    const setAccessToken = useAuthStore((s) => s.setAccessToken);
    const navigate = useNavigate();
    useEffect(() => {
        const token = params.get("access_token");
        if (token) {
            setAccessToken(token);
            navigate("/dashboard", { replace: true });
        }
        else {
            navigate("/login", { replace: true });
        }
    }, [params, setAccessToken, navigate]);
    return _jsx("div", { className: "min-h-screen flex items-center justify-center", children: "Signing you in\u2026" });
}
