import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useState, useEffect, useRef } from "react";
import { Archive, Folder, GitFork, Lock, Star, Shield, Activity, FileText, Brain, MessageSquare, Calendar, Download, UserCheck, RefreshCw, AlertTriangle, Send, Sparkles } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, } from "recharts";
import { StatCard } from "../components/StatCard";
import { useDashboardSummary } from "../hooks/useDashboard";
import { api } from "../lib/api";
const COLORS = ["#58a6ff", "#a371f7", "#3fb950", "#d29922", "#db6d28", "#f85149", "#8b949e"];
export default function Dashboard() {
    const { data: summary, refetch: refetchSummary, isLoading: summaryLoading } = useDashboardSummary();
    const [activeTab, setActiveTab] = useState("overview");
    const [syncStatus, setSyncStatus] = useState(null);
    // ---------------- SECURITY STATE ----------------
    const [secSummary, setSecSummary] = useState(null);
    const [secReports, setSecReports] = useState([]);
    const [selectedReport, setSelectedReport] = useState(null);
    // ---------------- CLUSTERING STATE ----------------
    const [clusterData, setClusterData] = useState({ clusters: [], duplicates: [] });
    const [clusteringLoading, setClusteringLoading] = useState(false);
    // ---------------- REPO DOCTOR STATE ----------------
    const [selectedRepoId, setSelectedRepoId] = useState("");
    const [doctorReport, setDoctorReport] = useState(null);
    const [doctorLoading, setDoctorLoading] = useState(false);
    // ---------------- PORTFOLIO STATE ----------------
    const [portfolioData, setPortfolioData] = useState(null);
    const [portfolioLoading, setPortfolioLoading] = useState(false);
    const [resumeDownloading, setResumeDownloading] = useState(false);
    // ---------------- WRAPPED STATE ----------------
    const [wrappedYear, setWrappedYear] = useState(2026);
    const [wrappedData, setWrappedData] = useState(null);
    const [wrappedLoading, setWrappedLoading] = useState(false);
    // ---------------- CHAT STATE ----------------
    const [chatMessages, setChatMessages] = useState([
        { sender: "ai", text: "Hi! I am your GitSense RAG Chat Assistant. Ask me anything about your repositories, code health, security risk levels, or duplicates!" }
    ]);
    const [chatInput, setChatInput] = useState("");
    const [chatLoading, setChatLoading] = useState(false);
    const chatEndRef = useRef(null);
    // ---------------- INTERVIEW STATE ----------------
    const [interviewRepoId, setInterviewRepoId] = useState("");
    const [interviewStage, setInterviewStage] = useState("setup");
    const [interviewQuestion, setInterviewQuestion] = useState("");
    const [interviewAnswer, setInterviewAnswer] = useState("");
    const [interviewHistory, setInterviewHistory] = useState([]);
    const [interviewLoading, setInterviewLoading] = useState(false);
    const [interviewSummary, setInterviewSummary] = useState("");
    // Auto-scroll chat
    useEffect(() => {
        chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [chatMessages]);
    // Load summary & check initial sync status
    const triggerCodeSync = async () => {
        try {
            setSyncStatus("running");
            await api.post("/repositories/sync");
            // poll status
            const interval = setInterval(async () => {
                const { data } = await api.get("/repositories/sync/status");
                if (data.status === "SUCCESS") {
                    clearInterval(interval);
                    setSyncStatus("success");
                    refetchSummary();
                }
                else if (data.status === "FAILED") {
                    clearInterval(interval);
                    setSyncStatus("failed");
                }
            }, 3000);
        }
        catch (e) {
            setSyncStatus("failed");
        }
    };
    // Load Security summaries
    const loadSecurityData = async () => {
        try {
            const summaryRes = await api.get("/security/summary");
            const reportsRes = await api.get("/security/reports");
            setSecSummary(summaryRes.data);
            setSecReports(reportsRes.data);
        }
        catch (e) {
            console.error(e);
        }
    };
    // Load Clustering
    const loadClusteringData = async () => {
        try {
            const { data } = await api.get("/repositories/clustering/results");
            setClusterData(data);
        }
        catch (e) {
            console.error(e);
        }
    };
    const runClustering = async () => {
        try {
            setClusteringLoading(true);
            await api.post("/repositories/clustering/run");
            setTimeout(async () => {
                await loadClusteringData();
                setClusteringLoading(false);
            }, 5000);
        }
        catch (e) {
            setClusteringLoading(false);
        }
    };
    // Load Repo Doctor
    const runDoctorDiagnostic = async () => {
        if (!selectedRepoId)
            return;
        try {
            setDoctorLoading(true);
            setDoctorReport(null);
            const { data } = await api.post(`/ai-reports/doctor/${selectedRepoId}`);
            setDoctorReport(data);
            setDoctorLoading(false);
        }
        catch (e) {
            setDoctorLoading(false);
        }
    };
    const checkExistingDoctorReport = async (repoId) => {
        if (!repoId)
            return;
        try {
            const { data } = await api.get(`/ai-reports/doctor/${repoId}`);
            setDoctorReport(data);
        }
        catch (e) {
            setDoctorReport(null);
        }
    };
    // Load Portfolio Analyzer
    const loadPortfolioData = async () => {
        try {
            setPortfolioLoading(true);
            const { data } = await api.get("/ai-reports/portfolio");
            setPortfolioData(data);
            setPortfolioLoading(false);
        }
        catch (e) {
            setPortfolioLoading(false);
        }
    };
    const downloadResume = async () => {
        try {
            setResumeDownloading(true);
            const response = await api.get("/ai-reports/resume/download", { responseType: "blob" });
            const blob = new Blob([response.data], { type: "application/pdf" });
            const link = document.createElement("a");
            link.href = window.URL.createObjectURL(blob);
            link.download = "Resume.pdf";
            link.click();
            setResumeDownloading(false);
        }
        catch (e) {
            setResumeDownloading(false);
        }
    };
    // Load Wrapped
    const loadWrappedData = async () => {
        try {
            setWrappedLoading(true);
            const { data } = await api.get(`/wrapped/${wrappedYear}`);
            setWrappedData(data);
            setWrappedLoading(false);
        }
        catch (e) {
            setWrappedLoading(false);
        }
    };
    // Chat message send
    const sendChatMessage = async () => {
        if (!chatInput.trim())
            return;
        const userMsg = chatInput;
        setChatInput("");
        setChatMessages(prev => [...prev, { sender: "user", text: userMsg }]);
        try {
            setChatLoading(true);
            const { data } = await api.post("/chat/message", { message: userMsg });
            setChatMessages(prev => [...prev, { sender: "ai", text: data.response }]);
            setChatLoading(false);
        }
        catch (e) {
            setChatMessages(prev => [...prev, { sender: "ai", text: "Error: Failed to fetch chat response." }]);
            setChatLoading(false);
        }
    };
    // Interview Coaches
    const startInterview = async () => {
        if (!interviewRepoId)
            return;
        try {
            setInterviewLoading(true);
            setInterviewHistory([]);
            const { data } = await api.post("/interview/start", { repository_id: interviewRepoId });
            setInterviewQuestion(data.question);
            setInterviewStage("active");
            setInterviewLoading(false);
        }
        catch (e) {
            setInterviewLoading(false);
        }
    };
    const respondInterview = async () => {
        if (!interviewAnswer.trim())
            return;
        const ans = interviewAnswer;
        setInterviewAnswer("");
        try {
            setInterviewLoading(true);
            const { data } = await api.post("/interview/respond", { answer: ans });
            setInterviewHistory(prev => [
                ...prev,
                { role: "candidate", content: ans, feedback: data.feedback, score: data.score }
            ]);
            if (data.is_finished) {
                setInterviewSummary(data.final_summary);
                setInterviewStage("finished");
            }
            else {
                setInterviewQuestion(data.next_question);
            }
            setInterviewLoading(false);
        }
        catch (e) {
            setInterviewLoading(false);
        }
    };
    // Hook tab loads
    useEffect(() => {
        if (activeTab === "security")
            loadSecurityData();
        if (activeTab === "clustering")
            loadClusteringData();
        if (activeTab === "portfolio")
            loadPortfolioData();
    }, [activeTab]);
    return (_jsxs("div", { className: "flex h-screen bg-[#0d1117] text-[#c9d1d9] overflow-hidden", children: [_jsxs("div", { className: "w-64 border-r border-[#30363d] bg-[#161b22] flex flex-col justify-between", children: [_jsxs("div", { className: "p-5", children: [_jsxs("div", { className: "flex items-center gap-2 mb-6", children: [_jsx(Sparkles, { className: "w-6 h-6 text-purple-400" }), _jsx("span", { className: "text-xl font-bold bg-gradient-to-r from-purple-400 to-blue-400 bg-clip-text text-transparent", children: "GitSense AI" })] }), _jsxs("nav", { className: "space-y-1", children: [_jsxs("button", { onClick: () => setActiveTab("overview"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "overview" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(Activity, { className: "w-4 h-4" }), " Overview"] }), _jsxs("button", { onClick: () => setActiveTab("security"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "security" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(Shield, { className: "w-4 h-4" }), " Security Center"] }), _jsxs("button", { onClick: () => setActiveTab("clustering"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "clustering" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(Brain, { className: "w-4 h-4" }), " Clusters & Duplicates"] }), _jsxs("button", { onClick: () => setActiveTab("doctor"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "doctor" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(Sparkles, { className: "w-4 h-4" }), " Repository Doctor"] }), _jsxs("button", { onClick: () => setActiveTab("portfolio"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "portfolio" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(FileText, { className: "w-4 h-4" }), " Resume & Gaps"] }), _jsxs("button", { onClick: () => setActiveTab("wrapped"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "wrapped" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(Calendar, { className: "w-4 h-4" }), " Git Wrapped"] }), _jsxs("button", { onClick: () => setActiveTab("chat"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "chat" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(MessageSquare, { className: "w-4 h-4" }), " Chat Assistant"] }), _jsxs("button", { onClick: () => setActiveTab("interview"), className: `w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${activeTab === "interview" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"}`, children: [_jsx(UserCheck, { className: "w-4 h-4" }), " Mock Interviewer"] })] })] }), _jsxs("div", { className: "p-5 border-t border-[#30363d] space-y-3", children: [_jsxs("button", { onClick: triggerCodeSync, disabled: syncStatus === "running", className: "w-full flex items-center justify-center gap-2 py-2 px-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm transition font-medium", children: [_jsx(RefreshCw, { className: `w-4 h-4 ${syncStatus === "running" ? "animate-spin" : ""}` }), syncStatus === "running" ? "Syncing..." : "Sync GitHub Account"] }), syncStatus === "success" && _jsx("p", { className: "text-xs text-green-400 text-center", children: "Sync Complete!" }), syncStatus === "failed" && _jsx("p", { className: "text-xs text-risk-high text-center font-bold", children: "Sync Failed." })] })] }), _jsxs("div", { className: "flex-1 overflow-y-auto p-8", children: [activeTab === "overview" && (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex justify-between items-center", children: [_jsx("h1", { className: "text-2xl font-bold", children: "Portfolio Overview" }), summaryLoading && _jsx("span", { className: "text-xs animate-pulse", children: "Refreshing..." })] }), summary && (_jsxs(_Fragment, { children: [_jsxs("div", { className: "grid grid-cols-2 md:grid-cols-4 gap-4", children: [_jsx(StatCard, { label: "Total Repositories", value: summary.total_repositories, icon: Folder }), _jsx(StatCard, { label: "Private", value: summary.private_repositories, icon: Lock, accent: "purple" }), _jsx(StatCard, { label: "Archived", value: summary.archived_repositories, icon: Archive, accent: "purple" }), _jsx(StatCard, { label: "Empty Repos", value: summary.empty_repositories, icon: Folder, accent: "purple" }), _jsx(StatCard, { label: "Total Stars", value: summary.total_stars, icon: Star, accent: "green" }), _jsx(StatCard, { label: "Total Forks", value: summary.total_forks, icon: GitFork, accent: "green" }), _jsx(StatCard, { label: "Open Issues", value: summary.total_open_issues, icon: Folder }), _jsx(StatCard, { label: "Forked Repos", value: summary.forked_repositories, icon: GitFork })] }), _jsxs("div", { className: "grid grid-cols-1 md:grid-cols-2 gap-6", children: [_jsxs("div", { className: "glass rounded-xl p-5", children: [_jsx("h2", { className: "text-lg font-semibold mb-4", children: "Top Programming Languages" }), _jsxs("div", { className: "flex items-center justify-between", children: [_jsx(ResponsiveContainer, { width: "50%", height: 240, children: _jsxs(PieChart, { children: [_jsx(Pie, { data: summary.top_languages, dataKey: "bytes", nameKey: "language", innerRadius: 50, outerRadius: 80, paddingAngle: 2, children: summary.top_languages.map((_, i) => (_jsx(Cell, { fill: COLORS[i % COLORS.length] }, i))) }), _jsx(Tooltip, { contentStyle: { background: "#161b22", border: "1px solid #30363d" } })] }) }), _jsx("div", { className: "w-1/2 space-y-2", children: summary.top_languages.map((lang, idx) => (_jsxs("div", { className: "flex items-center gap-2 text-xs", children: [_jsx("span", { className: "w-3 h-3 rounded-full", style: { backgroundColor: COLORS[idx % COLORS.length] } }), _jsxs("span", { children: [lang.language, ": ", (lang.bytes / 1024).toFixed(0), " KB"] })] }, idx))) })] })] }), _jsxs("div", { className: "glass rounded-xl p-5 flex flex-col justify-center items-center text-center space-y-3", children: [_jsx(Sparkles, { className: "w-12 h-12 text-purple-400" }), _jsx("h3", { className: "text-lg font-bold", children: "Ready to diagnostic review?" }), _jsx("p", { className: "text-sm text-gray-400 max-w-sm", children: "Run the Repository Doctor or Portfolio Analyzer to inspect code quality, architecture roadmap, and vulnerabilities." }), _jsx("button", { onClick: () => setActiveTab("doctor"), className: "px-4 py-2 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition font-medium", children: "Start diagnostics" })] })] })] }))] })), activeTab === "security" && (_jsxs("div", { className: "space-y-6", children: [_jsx("h1", { className: "text-2xl font-bold", children: "Security Center" }), secSummary && (_jsxs("div", { className: "grid grid-cols-2 md:grid-cols-4 gap-4", children: [_jsx(StatCard, { label: "Audited Repositories", value: secSummary.total_scanned_repositories, icon: Shield }), _jsx(StatCard, { label: "Critical Risks", value: secSummary.critical_risk_repositories, icon: AlertTriangle, accent: "purple" }), _jsx(StatCard, { label: "High Risks", value: secSummary.high_risk_repositories, icon: AlertTriangle, accent: "purple" }), _jsx(StatCard, { label: "Total Exposed Secrets", value: secSummary.total_secrets_found, icon: Lock, accent: "purple" })] })), _jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-3 gap-6", children: [_jsxs("div", { className: "lg:col-span-2 glass rounded-xl p-5 space-y-3", children: [_jsx("h2", { className: "text-lg font-semibold", children: "Repository Audits" }), _jsxs("div", { className: "divide-y divide-[#30363d] overflow-hidden max-h-96 overflow-y-auto", children: [secReports.map((report) => {
                                                        return (_jsxs("div", { className: "flex justify-between items-center py-3", children: [_jsxs("div", { children: [_jsxs("p", { className: "text-sm font-semibold", children: ["Report ID: ", report.id.substring(0, 8)] }), _jsxs("p", { className: "text-xs text-gray-400", children: ["Scanned at: ", new Date(report.scanned_at).toLocaleString()] })] }), _jsxs("div", { className: "flex items-center gap-3", children: [_jsx("span", { className: `px-2 py-1 rounded text-xs font-bold ${report.risk_level === "critical" ? "bg-red-950 text-red-300 border border-red-900" :
                                                                                report.risk_level === "high" ? "bg-orange-950 text-orange-300 border border-orange-900" :
                                                                                    report.risk_level === "medium" ? "bg-yellow-950 text-yellow-300 border border-yellow-900" :
                                                                                        "bg-green-950 text-green-300 border border-green-900"}`, children: report.risk_level.toUpperCase() }), _jsx("button", { onClick: () => setSelectedReport(report), className: "px-3 py-1 bg-[#21262d] hover:bg-[#30363d] rounded text-xs transition", children: "View details" })] })] }, report.id));
                                                    }), secReports.length === 0 && _jsx("p", { className: "text-xs text-gray-400 py-3", children: "No scans completed. Trigger a scan from the repositories list or run sync." })] })] }), _jsxs("div", { className: "glass rounded-xl p-5 space-y-4", children: [_jsx("h2", { className: "text-lg font-semibold", children: "Audit Details" }), selectedReport ? (_jsxs("div", { className: "space-y-3 text-sm", children: [_jsxs("p", { children: [_jsx("strong", { children: "Risk Rating:" }), " ", _jsx("span", { className: "capitalize", children: selectedReport.risk_level })] }), _jsxs("p", { children: [_jsx("strong", { children: "Secrets Found:" }), " ", selectedReport.secrets_found] }), _jsxs("p", { children: [_jsx("strong", { children: "Vulnerable Packages:" }), " ", selectedReport.vulnerable_dependencies] }), _jsxs("div", { className: "border-t border-[#30363d] pt-3", children: [_jsx("p", { className: "font-semibold mb-2 text-xs", children: "FINDINGS LIST:" }), _jsxs("div", { className: "space-y-2 max-h-48 overflow-y-auto", children: [selectedReport.findings_json && selectedReport.findings_json.map((finding, idx) => (_jsxs("div", { className: "p-2 rounded bg-[#161b22] text-xs space-y-1 border border-[#30363d]", children: [_jsx("p", { className: "font-bold text-[#58a6ff]", children: finding.tool.toUpperCase() }), _jsx("p", { className: "text-gray-300", children: finding.message }), _jsxs("p", { className: "text-gray-500 font-mono text-[10px]", children: [finding.file, ":", finding.line] })] }, idx))), (!selectedReport.findings_json || selectedReport.findings_json.length === 0) && (_jsx("p", { className: "text-xs text-gray-400", children: "No vulnerability findings recorded." }))] })] })] })) : (_jsx("p", { className: "text-xs text-gray-400", children: "Select a report from the table to inspect files, vulnerable dependencies, and secrets warnings." }))] })] })] })), activeTab === "clustering" && (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex justify-between items-center", children: [_jsx("h1", { className: "text-2xl font-bold", children: "Clustering & Duplicate Detection" }), _jsxs("button", { onClick: runClustering, disabled: clusteringLoading, className: "flex items-center gap-2 py-2 px-4 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition", children: [_jsx(Brain, { className: "w-4 h-4" }), clusteringLoading ? "Analyzing..." : "Re-run Clustering Analysis"] })] }), _jsxs("div", { className: "grid grid-cols-1 md:grid-cols-2 gap-6", children: [_jsxs("div", { className: "glass rounded-xl p-5 space-y-4", children: [_jsxs("h2", { className: "text-lg font-bold flex items-center gap-2", children: [_jsx(AlertTriangle, { className: "text-yellow-500 w-5 h-5" }), " Duplicate Repositories"] }), _jsx("p", { className: "text-xs text-gray-400", children: "Pairwise cosine similarities based on README + project file structures." }), _jsxs("div", { className: "space-y-3", children: [clusterData.duplicates && clusterData.duplicates.map((dup, idx) => (_jsxs("div", { className: "p-3 bg-yellow-950/20 border border-yellow-900/50 rounded-lg text-sm space-y-1", children: [_jsx("p", { className: "font-semibold text-yellow-300", children: "Potential Duplicate Detected" }), _jsxs("p", { className: "text-xs text-gray-300", children: [_jsx("strong", { children: dup.duplicate_repo_name }), " is ", _jsxs("strong", { children: [(dup.similarity * 100).toFixed(1), "% similar"] }), " to ", _jsx("strong", { children: dup.original_repo_name }), "."] })] }, idx))), (!clusterData.duplicates || clusterData.duplicates.length === 0) && (_jsx("p", { className: "text-xs text-green-400 font-semibold", children: "No duplicate repositories flagged. Your projects are highly unique!" }))] })] }), _jsxs("div", { className: "glass rounded-xl p-5 space-y-4", children: [_jsxs("h2", { className: "text-lg font-bold flex items-center gap-2", children: [_jsx(Folder, { className: "text-purple-400 w-5 h-5" }), " AI Categories (KMeans Clusters)"] }), _jsx("p", { className: "text-xs text-gray-400", children: "Semantic grouping of repositories based on functionality, tech stack, and topics." }), _jsx("div", { className: "space-y-3 max-h-96 overflow-y-auto", children: clusterData.clusters && clusterData.clusters.map((c, idx) => (_jsxs("div", { className: "p-4 bg-[#161b22] border border-[#30363d] rounded-lg", children: [_jsx("h3", { className: "font-semibold text-purple-300 mb-2", children: c.label }), _jsx("ul", { className: "space-y-1", children: c.repositories.map((repo, rIdx) => (_jsxs("li", { className: "text-xs text-gray-300 flex items-center gap-2", children: [_jsx("span", { className: "w-1.5 h-1.5 rounded-full bg-blue-400" }), typeof repo === 'string' ? repo : repo.full_name] }, rIdx))) })] }, idx))) })] })] })] })), activeTab === "doctor" && (_jsxs("div", { className: "space-y-6", children: [_jsx("h1", { className: "text-2xl font-bold", children: "Repository Doctor" }), _jsx("p", { className: "text-xs text-gray-400", children: "Select a project to generate a code audit, strengths analysis, maturity rating, and actionable roadmap checklist." }), _jsxs("div", { className: "flex gap-4", children: [_jsxs("select", { value: selectedRepoId, onChange: (e) => {
                                            setSelectedRepoId(e.target.value);
                                            checkExistingDoctorReport(e.target.value);
                                        }, className: "bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm max-w-md w-full", children: [_jsx("option", { value: "", children: "Select a repository..." }), clusterData.clusters && clusterData.clusters.flatMap((c) => c.repositories).map((repo) => (_jsx("option", { value: repo.id || repo, children: repo.full_name || repo }, repo.id || repo)))] }), _jsx("button", { onClick: runDoctorDiagnostic, disabled: doctorLoading || !selectedRepoId, className: "px-4 py-2 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm transition font-medium", children: doctorLoading ? "Diagnosing..." : "Run AI Diagnostics" })] }), doctorReport && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-3 gap-6", children: [_jsxs("div", { className: "lg:col-span-2 glass rounded-xl p-6 space-y-4", children: [_jsxs("div", { className: "flex justify-between items-center", children: [_jsx("h2", { className: "text-xl font-bold", children: "Diagnostic Report" }), _jsx("span", { className: "px-3 py-1 bg-blue-950 text-blue-300 rounded text-xs font-semibold", children: doctorReport.maturity_level })] }), _jsxs("div", { className: "space-y-2", children: [_jsx("h3", { className: "font-semibold text-sm text-[#58a6ff]", children: "PROJECT PURPOSE" }), _jsx("p", { className: "text-sm text-gray-300", children: doctorReport.purpose })] }), _jsxs("div", { className: "space-y-2", children: [_jsx("h3", { className: "font-semibold text-sm text-[#58a6ff]", children: "ARCHITECTURE AUDIT" }), _jsx("p", { className: "text-sm text-gray-300 leading-relaxed", children: doctorReport.architecture_review })] }), _jsxs("div", { className: "grid grid-cols-1 md:grid-cols-2 gap-4", children: [_jsxs("div", { className: "p-4 bg-green-950/10 border border-green-900/30 rounded-lg", children: [_jsx("h4", { className: "font-bold text-xs text-green-400 mb-2", children: "STRENGTHS" }), _jsx("ul", { className: "text-xs space-y-1 list-disc list-inside", children: doctorReport.strengths_json.map((s, i) => _jsx("li", { children: s }, i)) })] }), _jsxs("div", { className: "p-4 bg-red-950/10 border border-red-900/30 rounded-lg", children: [_jsx("h4", { className: "font-bold text-xs text-red-400 mb-2", children: "WEAKNESSES" }), _jsx("ul", { className: "text-xs space-y-1 list-disc list-inside", children: doctorReport.weaknesses_json.map((w, i) => _jsx("li", { children: w }, i)) })] })] })] }), _jsxs("div", { className: "glass rounded-xl p-5 space-y-6", children: [_jsxs("div", { className: "text-center space-y-2", children: [_jsx("h3", { className: "font-semibold text-sm text-gray-400", children: "Resume Value Score" }), _jsxs("div", { className: "text-4xl font-extrabold bg-gradient-to-r from-purple-400 to-blue-400 bg-clip-text text-transparent", children: [doctorReport.resume_value_score, " ", _jsx("span", { className: "text-sm text-gray-500", children: "/ 100" })] }), _jsx("div", { className: "w-full bg-[#161b22] h-2 rounded-full overflow-hidden", children: _jsx("div", { className: "bg-purple-500 h-full rounded-full", style: { width: `${doctorReport.resume_value_score}%` } }) })] }), _jsxs("div", { className: "space-y-3", children: [_jsx("h3", { className: "font-semibold text-xs text-gray-400 tracking-wider", children: "SUGGESTED ROADMAP" }), _jsx("div", { className: "space-y-2", children: doctorReport.suggested_roadmap_json.map((item, i) => (_jsxs("label", { className: "flex items-start gap-3 p-2.5 rounded bg-[#161b22] hover:bg-[#21262d] transition text-xs cursor-pointer", children: [_jsx("input", { type: "checkbox", className: "mt-0.5 rounded border-[#30363d] bg-transparent text-purple-600 focus:ring-0" }), _jsx("span", { children: item })] }, i))) })] })] })] }))] })), activeTab === "portfolio" && (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex justify-between items-center", children: [_jsx("h1", { className: "text-2xl font-bold", children: "Resume & Gaps Analyzer" }), _jsxs("button", { onClick: downloadResume, disabled: resumeDownloading, className: "flex items-center gap-2 py-2.5 px-4 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition font-medium", children: [_jsx(Download, { className: "w-4 h-4" }), resumeDownloading ? "Exporting PDF..." : "Export Resume (PDF)"] })] }), portfolioLoading && _jsx("div", { className: "text-xs animate-pulse", children: "Running Portfolio Audit..." }), portfolioData && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-3 gap-6", children: [_jsxs("div", { className: "lg:col-span-2 glass rounded-xl p-6 space-y-4", children: [_jsx("h2", { className: "text-lg font-bold text-[#58a6ff]", children: "Portfolio Assessment" }), _jsx("p", { className: "text-sm text-gray-300 leading-relaxed", children: portfolioData.assessment }), _jsxs("div", { className: "space-y-2 pt-2", children: [_jsx("h3", { className: "font-semibold text-sm text-[#58a6ff]", children: "Portfolio Highlights" }), _jsx("ul", { className: "space-y-1.5", children: portfolioData.project_highlights.map((h, idx) => (_jsxs("li", { className: "text-xs text-gray-300 flex items-start gap-2", children: [_jsx(Sparkles, { className: "w-4 h-4 text-yellow-500 mt-0.5" }), _jsx("span", { children: h })] }, idx))) })] })] }), _jsxs("div", { className: "glass rounded-xl p-5 space-y-4", children: [_jsx("h2", { className: "text-lg font-semibold", children: "Gaps & Checklist" }), _jsx("div", { className: "space-y-2", children: portfolioData.gaps.map((g, idx) => (_jsxs("div", { className: "p-3 rounded-lg bg-red-950/10 border border-red-900/30 text-xs", children: [_jsx("p", { className: "font-bold text-red-400 mb-1", children: "GAP DETECTED" }), _jsx("p", { className: "text-gray-300", children: g })] }, idx))) }), _jsxs("div", { className: "border-t border-[#30363d] pt-4 space-y-2", children: [_jsx("h3", { className: "font-semibold text-xs text-gray-400", children: "IMPROVEMENT ACTION ITEMS" }), portfolioData.suggestions.map((s, idx) => (_jsxs("label", { className: "flex items-start gap-2 text-xs", children: [_jsx("input", { type: "checkbox", className: "mt-0.5 rounded border-[#30363d]" }), _jsx("span", { className: "text-gray-300", children: s })] }, idx)))] })] })] }))] })), activeTab === "wrapped" && (_jsxs("div", { className: "space-y-6 max-w-2xl mx-auto", children: [_jsx("h1", { className: "text-2xl font-bold text-center", children: "Git Wrapped Recap" }), _jsx("p", { className: "text-sm text-gray-400 text-center", children: "Export a yearly shareable statistics summary and review your custom AI developer persona card." }), _jsxs("div", { className: "flex justify-center gap-4", children: [_jsx("input", { type: "number", value: wrappedYear, onChange: (e) => setWrappedYear(parseInt(e.target.value)), className: "bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm text-center w-28" }), _jsx("button", { onClick: loadWrappedData, disabled: wrappedLoading, className: "px-4 py-2 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm font-medium transition", children: wrappedLoading ? "Unwrapping..." : "Generate Wrapped" })] }), wrappedData && (_jsxs("div", { className: "relative rounded-2xl overflow-hidden border border-purple-500/30 bg-gradient-to-br from-[#1b103c] via-[#090b21] to-[#0a1931] p-8 shadow-2xl text-center space-y-6", children: [_jsx("div", { className: "absolute top-4 right-4 text-purple-400 font-bold tracking-widest text-lg opacity-40", children: wrappedData.year }), _jsxs("div", { className: "space-y-2", children: [_jsx("p", { className: "text-xs uppercase tracking-widest text-purple-400", children: "YOUR CODER PERSONA" }), _jsx("h2", { className: "text-3xl font-extrabold bg-gradient-to-r from-purple-400 via-pink-400 to-blue-400 bg-clip-text text-transparent drop-shadow", children: wrappedData.persona })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4 py-4 max-w-md mx-auto", children: [_jsxs("div", { className: "p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50", children: [_jsx("p", { className: "text-2xl font-black text-blue-400", children: wrappedData.total_commits }), _jsx("p", { className: "text-[10px] uppercase text-gray-400", children: "Total Commits" })] }), _jsxs("div", { className: "p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50", children: [_jsx("p", { className: "text-2xl font-black text-purple-400", children: wrappedData.top_month }), _jsx("p", { className: "text-[10px] uppercase text-gray-400", children: "Peak Month" })] }), _jsxs("div", { className: "p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50", children: [_jsx("p", { className: "text-2xl font-black text-green-400", children: wrappedData.top_day }), _jsx("p", { className: "text-[10px] uppercase text-gray-400", children: "Most Active Day" })] }), _jsxs("div", { className: "p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50", children: [_jsx("p", { className: "text-2xl font-black text-yellow-400", children: wrappedData.overall_health_grade }), _jsx("p", { className: "text-[10px] uppercase text-gray-400", children: "Health Grade" })] })] }), _jsxs("p", { className: "text-sm text-gray-300 italic px-6 leading-relaxed", children: ["\"", wrappedData.summary_message, "\""] })] }))] })), activeTab === "chat" && (_jsxs("div", { className: "flex flex-col h-[calc(100vh-8rem)] glass rounded-xl overflow-hidden border border-[#30363d]", children: [_jsxs("div", { className: "px-5 py-4 border-b border-[#30363d] bg-[#161b22] flex items-center gap-2", children: [_jsx(Sparkles, { className: "w-5 h-5 text-purple-400" }), _jsx("span", { className: "font-bold", children: "Portfolio Chat Assistant" }), _jsx("span", { className: "text-[10px] text-gray-400 font-semibold px-2 py-0.5 bg-[#21262d] rounded", children: "RAG Model Enabled" })] }), _jsxs("div", { className: "flex-1 p-6 overflow-y-auto space-y-4 bg-[#0d1117]/80", children: [chatMessages.map((msg, i) => (_jsx("div", { className: `flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`, children: _jsx("div", { className: `max-w-lg p-3.5 rounded-2xl text-sm leading-relaxed border ${msg.sender === "user"
                                                ? "bg-purple-600 text-white border-purple-700"
                                                : "bg-[#161b22] text-[#c9d1d9] border-[#30363d]"}`, children: msg.text }) }, i))), chatLoading && (_jsx("div", { className: "flex justify-start", children: _jsx("div", { className: "max-w-xs p-3 rounded-2xl bg-[#161b22] text-xs text-gray-400 border border-[#30363d] animate-pulse", children: "GitSense AI is searching codebase metrics..." }) })), _jsx("div", { ref: chatEndRef })] }), _jsxs("div", { className: "p-4 border-t border-[#30363d] bg-[#161b22] flex gap-3", children: [_jsx("input", { type: "text", value: chatInput, onChange: (e) => setChatInput(e.target.value), onKeyDown: (e) => e.key === "Enter" && sendChatMessage(), placeholder: "Ask e.g. Which repo is most mature? What vulnerabilities are present? How do I improve?", className: "flex-1 bg-[#0d1117] border border-[#30363d] rounded-lg px-4 py-2.5 text-sm" }), _jsx("button", { onClick: sendChatMessage, disabled: chatLoading, className: "p-2.5 bg-purple-700 hover:bg-purple-800 text-white rounded-lg transition", children: _jsx(Send, { className: "w-5 h-5" }) })] })] })), activeTab === "interview" && (_jsxs("div", { className: "space-y-6 max-w-3xl mx-auto", children: [_jsxs("h1", { className: "text-2xl font-bold flex items-center gap-2", children: [_jsx(UserCheck, { className: "w-6 h-6 text-purple-400" }), " AI Mock Interview Coach"] }), interviewStage === "setup" && (_jsxs("div", { className: "glass rounded-xl p-6 space-y-4", children: [_jsx("p", { className: "text-sm text-gray-400", children: "Select one of your synced repositories to run a project-based mock technical interview. The Coach will query design choices, scalability, and code structure." }), _jsxs("div", { className: "flex gap-4", children: [_jsxs("select", { value: interviewRepoId, onChange: (e) => setInterviewRepoId(e.target.value), className: "bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm max-w-md w-full", children: [_jsx("option", { value: "", children: "Select a repository to interview on..." }), clusterData.clusters && clusterData.clusters.flatMap((c) => c.repositories).map((repo) => (_jsx("option", { value: repo.id || repo, children: repo.full_name || repo }, repo.id || repo)))] }), _jsx("button", { onClick: startInterview, disabled: interviewLoading || !interviewRepoId, className: "px-4 py-2 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition", children: interviewLoading ? "Starting..." : "Start Interview" })] })] })), interviewStage === "active" && (_jsxs("div", { className: "space-y-6", children: [_jsx("div", { className: "space-y-4", children: interviewHistory.map((h, i) => (_jsxs("div", { className: "p-4 rounded-xl border border-[#30363d] bg-[#161b22] space-y-2 text-sm", children: [_jsx("p", { className: "font-bold text-[#58a6ff]", children: "Candidate Answer" }), _jsxs("p", { className: "text-gray-300 font-mono italic", children: ["\"", h.content, "\""] }), _jsxs("div", { className: "pt-2 border-t border-[#30363d]/50 space-y-1", children: [_jsxs("p", { className: "text-xs text-yellow-400 font-bold", children: ["Interviewer Score: ", h.score, "/10"] }), _jsxs("p", { className: "text-xs text-gray-400", children: [_jsx("strong", { children: "Feedback:" }), " ", h.feedback] })] })] }, i))) }), _jsxs("div", { className: "glass rounded-xl p-6 space-y-4 border border-purple-500/20", children: [_jsxs("div", { className: "flex items-center gap-2", children: [_jsx(Brain, { className: "w-5 h-5 text-purple-400" }), _jsx("span", { className: "font-semibold text-purple-300", children: "Technical Interviewer" })] }), _jsx("p", { className: "text-sm leading-relaxed", children: interviewQuestion }), _jsxs("div", { className: "space-y-3 pt-3", children: [_jsx("textarea", { rows: 4, value: interviewAnswer, onChange: (e) => setInterviewAnswer(e.target.value), placeholder: "Write your technical explanation here...", className: "w-full bg-[#0d1117] border border-[#30363d] rounded-lg p-3 text-sm focus:border-purple-500 focus:ring-0" }), _jsx("button", { onClick: respondInterview, disabled: interviewLoading || !interviewAnswer.trim(), className: "w-full py-2.5 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm font-semibold transition", children: interviewLoading ? "Submitting response..." : "Submit Answer" })] })] })] })), interviewStage === "finished" && (_jsxs("div", { className: "glass rounded-xl p-6 text-center space-y-4 border border-green-500/20", children: [_jsx(UserCheck, { className: "w-12 h-12 text-green-400 mx-auto" }), _jsx("h2", { className: "text-xl font-bold text-green-400", children: "Mock Interview Complete" }), _jsx("p", { className: "text-sm text-gray-300 leading-relaxed max-w-lg mx-auto", children: interviewSummary }), _jsx("button", { onClick: () => setInterviewStage("setup"), className: "px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition mt-4", children: "Start Another Interview" })] }))] }))] })] }));
}
