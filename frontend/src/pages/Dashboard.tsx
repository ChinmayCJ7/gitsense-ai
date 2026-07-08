import { useState, useEffect, useRef } from "react";
import {
  Archive,
  Folder,
  GitFork,
  Lock,
  Star,
  Shield,
  Activity,
  FileText,
  Brain,
  MessageSquare,
  Calendar,
  Download,
  UserCheck,
  RefreshCw,
  AlertTriangle,
  Send,
  Sparkles
} from "lucide-react";
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import { StatCard } from "../components/StatCard";
import { useDashboardSummary } from "../hooks/useDashboard";
import { api } from "../lib/api";

const COLORS = ["#58a6ff", "#a371f7", "#3fb950", "#d29922", "#db6d28", "#f85149", "#8b949e"];

type ActiveTab = "overview" | "security" | "clustering" | "doctor" | "portfolio" | "wrapped" | "chat" | "interview";

export default function Dashboard() {
  const { data: summary, refetch: refetchSummary, isLoading: summaryLoading } = useDashboardSummary();
  const [activeTab, setActiveTab] = useState<ActiveTab>("overview");
  const [syncStatus, setSyncStatus] = useState<string | null>(null);

  // ---------------- SECURITY STATE ----------------
  const [secSummary, setSecSummary] = useState<any>(null);
  const [secReports, setSecReports] = useState<any[]>([]);
  const [selectedReport, setSelectedReport] = useState<any>(null);

  // ---------------- CLUSTERING STATE ----------------
  const [clusterData, setClusterData] = useState<any>({ clusters: [], duplicates: [] });
  const [clusteringLoading, setClusteringLoading] = useState(false);

  // ---------------- REPO DOCTOR STATE ----------------
  const [selectedRepoId, setSelectedRepoId] = useState<string>("");
  const [doctorReport, setDoctorReport] = useState<any>(null);
  const [doctorLoading, setDoctorLoading] = useState(false);

  // ---------------- PORTFOLIO STATE ----------------
  const [portfolioData, setPortfolioData] = useState<any>(null);
  const [portfolioLoading, setPortfolioLoading] = useState(false);
  const [resumeDownloading, setResumeDownloading] = useState(false);

  // ---------------- WRAPPED STATE ----------------
  const [wrappedYear, setWrappedYear] = useState<number>(2026);
  const [wrappedData, setWrappedData] = useState<any>(null);
  const [wrappedLoading, setWrappedLoading] = useState(false);

  // ---------------- CHAT STATE ----------------
  const [chatMessages, setChatMessages] = useState<{ sender: "user" | "ai"; text: string }[]>([
    { sender: "ai", text: "Hi! I am your GitSense RAG Chat Assistant. Ask me anything about your repositories, code health, security risk levels, or duplicates!" }
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // ---------------- INTERVIEW STATE ----------------
  const [interviewRepoId, setInterviewRepoId] = useState("");
  const [interviewStage, setInterviewStage] = useState<"setup" | "active" | "finished">("setup");
  const [interviewQuestion, setInterviewQuestion] = useState("");
  const [interviewAnswer, setInterviewAnswer] = useState("");
  const [interviewHistory, setInterviewHistory] = useState<{ role: string; content: string; score?: number; feedback?: string }[]>([]);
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
        } else if (data.status === "FAILED") {
          clearInterval(interval);
          setSyncStatus("failed");
        }
      }, 3000);
    } catch (e) {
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
    } catch (e) {
      console.error(e);
    }
  };

  // Load Clustering
  const loadClusteringData = async () => {
    try {
      const { data } = await api.get("/repositories/clustering/results");
      setClusterData(data);
    } catch (e) {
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
    } catch (e) {
      setClusteringLoading(false);
    }
  };

  // Load Repo Doctor
  const runDoctorDiagnostic = async () => {
    if (!selectedRepoId) return;
    try {
      setDoctorLoading(true);
      setDoctorReport(null);
      const { data } = await api.post(`/ai-reports/doctor/${selectedRepoId}`);
      setDoctorReport(data);
      setDoctorLoading(false);
    } catch (e) {
      setDoctorLoading(false);
    }
  };

  const checkExistingDoctorReport = async (repoId: string) => {
    if (!repoId) return;
    try {
      const { data } = await api.get(`/ai-reports/doctor/${repoId}`);
      setDoctorReport(data);
    } catch (e) {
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
    } catch (e) {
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
    } catch (e) {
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
    } catch (e) {
      setWrappedLoading(false);
    }
  };

  // Chat message send
  const sendChatMessage = async () => {
    if (!chatInput.trim()) return;
    const userMsg = chatInput;
    setChatInput("");
    setChatMessages(prev => [...prev, { sender: "user", text: userMsg }]);
    try {
      setChatLoading(true);
      const { data } = await api.post("/chat/message", { message: userMsg });
      setChatMessages(prev => [...prev, { sender: "ai", text: data.response }]);
      setChatLoading(false);
    } catch (e) {
      setChatMessages(prev => [...prev, { sender: "ai", text: "Error: Failed to fetch chat response." }]);
      setChatLoading(false);
    }
  };

  // Interview Coaches
  const startInterview = async () => {
    if (!interviewRepoId) return;
    try {
      setInterviewLoading(true);
      setInterviewHistory([]);
      const { data } = await api.post("/interview/start", { repository_id: interviewRepoId });
      setInterviewQuestion(data.question);
      setInterviewStage("active");
      setInterviewLoading(false);
    } catch (e) {
      setInterviewLoading(false);
    }
  };

  const respondInterview = async () => {
    if (!interviewAnswer.trim()) return;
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
      } else {
        setInterviewQuestion(data.next_question);
      }
      setInterviewLoading(false);
    } catch (e) {
      setInterviewLoading(false);
    }
  };

  // Hook tab loads
  useEffect(() => {
    if (activeTab === "security") loadSecurityData();
    if (activeTab === "clustering") loadClusteringData();
    if (activeTab === "portfolio") loadPortfolioData();
  }, [activeTab]);

  return (
    <div className="flex h-screen bg-[#0d1117] text-[#c9d1d9] overflow-hidden">
      {/* Sidebar Navigation */}
      <div className="w-64 border-r border-[#30363d] bg-[#161b22] flex flex-col justify-between">
        <div className="p-5">
          <div className="flex items-center gap-2 mb-6">
            <Sparkles className="w-6 h-6 text-purple-400" />
            <span className="text-xl font-bold bg-gradient-to-r from-purple-400 to-blue-400 bg-clip-text text-transparent">
              GitSense AI
            </span>
          </div>
          
          <nav className="space-y-1">
            <button
              onClick={() => setActiveTab("overview")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "overview" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <Activity className="w-4 h-4" /> Overview
            </button>
            <button
              onClick={() => setActiveTab("security")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "security" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <Shield className="w-4 h-4" /> Security Center
            </button>
            <button
              onClick={() => setActiveTab("clustering")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "clustering" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <Brain className="w-4 h-4" /> Clusters & Duplicates
            </button>
            <button
              onClick={() => setActiveTab("doctor")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "doctor" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <Sparkles className="w-4 h-4" /> Repository Doctor
            </button>
            <button
              onClick={() => setActiveTab("portfolio")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "portfolio" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <FileText className="w-4 h-4" /> Resume & Gaps
            </button>
            <button
              onClick={() => setActiveTab("wrapped")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "wrapped" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <Calendar className="w-4 h-4" /> Git Wrapped
            </button>
            <button
              onClick={() => setActiveTab("chat")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "chat" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <MessageSquare className="w-4 h-4" /> Chat Assistant
            </button>
            <button
              onClick={() => setActiveTab("interview")}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                activeTab === "interview" ? "bg-purple-950/40 text-purple-300 border border-purple-900/50" : "hover:bg-[#21262d]"
              }`}
            >
              <UserCheck className="w-4 h-4" /> Mock Interviewer
            </button>
          </nav>
        </div>

        <div className="p-5 border-t border-[#30363d] space-y-3">
          <button
            onClick={triggerCodeSync}
            disabled={syncStatus === "running"}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm transition font-medium"
          >
            <RefreshCw className={`w-4 h-4 ${syncStatus === "running" ? "animate-spin" : ""}`} />
            {syncStatus === "running" ? "Syncing..." : "Sync GitHub Account"}
          </button>
          {syncStatus === "success" && <p className="text-xs text-green-400 text-center">Sync Complete!</p>}
          {syncStatus === "failed" && <p className="text-xs text-risk-high text-center font-bold">Sync Failed.</p>}
        </div>
      </div>

      {/* Main Panel Content */}
      <div className="flex-1 overflow-y-auto p-8">
        
        {/* OVERVIEW TAB */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            <div className="flex justify-between items-center">
              <h1 className="text-2xl font-bold">Portfolio Overview</h1>
              {summaryLoading && <span className="text-xs animate-pulse">Refreshing...</span>}
            </div>

            {summary && (
              <>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <StatCard label="Total Repositories" value={summary.total_repositories} icon={Folder} />
                  <StatCard label="Private" value={summary.private_repositories} icon={Lock} accent="purple" />
                  <StatCard label="Archived" value={summary.archived_repositories} icon={Archive} accent="purple" />
                  <StatCard label="Empty Repos" value={summary.empty_repositories} icon={Folder} accent="purple" />
                  <StatCard label="Total Stars" value={summary.total_stars} icon={Star} accent="green" />
                  <StatCard label="Total Forks" value={summary.total_forks} icon={GitFork} accent="green" />
                  <StatCard label="Open Issues" value={summary.total_open_issues} icon={Folder} />
                  <StatCard label="Forked Repos" value={summary.forked_repositories} icon={GitFork} />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="glass rounded-xl p-5">
                    <h2 className="text-lg font-semibold mb-4">Top Programming Languages</h2>
                    <div className="flex items-center justify-between">
                      <ResponsiveContainer width="50%" height={240}>
                        <PieChart>
                          <Pie
                            data={summary.top_languages}
                            dataKey="bytes"
                            nameKey="language"
                            innerRadius={50}
                            outerRadius={80}
                            paddingAngle={2}
                          >
                            {summary.top_languages.map((_, i) => (
                              <Cell key={i} fill={COLORS[i % COLORS.length]} />
                            ))}
                          </Pie>
                          <Tooltip contentStyle={{ background: "#161b22", border: "1px solid #30363d" }} />
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="w-1/2 space-y-2">
                        {summary.top_languages.map((lang, idx) => (
                          <div key={idx} className="flex items-center gap-2 text-xs">
                            <span className="w-3 h-3 rounded-full" style={{ backgroundColor: COLORS[idx % COLORS.length] }} />
                            <span>{lang.language}: {(lang.bytes / 1024).toFixed(0)} KB</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="glass rounded-xl p-5 flex flex-col justify-center items-center text-center space-y-3">
                    <Sparkles className="w-12 h-12 text-purple-400" />
                    <h3 className="text-lg font-bold">Ready to diagnostic review?</h3>
                    <p className="text-sm text-gray-400 max-w-sm">Run the Repository Doctor or Portfolio Analyzer to inspect code quality, architecture roadmap, and vulnerabilities.</p>
                    <button 
                      onClick={() => setActiveTab("doctor")}
                      className="px-4 py-2 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition font-medium"
                    >
                      Start diagnostics
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* SECURITY CENTER TAB */}
        {activeTab === "security" && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Security Center</h1>
            
            {secSummary && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <StatCard label="Audited Repositories" value={secSummary.total_scanned_repositories} icon={Shield} />
                <StatCard label="Critical Risks" value={secSummary.critical_risk_repositories} icon={AlertTriangle} accent="purple" />
                <StatCard label="High Risks" value={secSummary.high_risk_repositories} icon={AlertTriangle} accent="purple" />
                <StatCard label="Total Exposed Secrets" value={secSummary.total_secrets_found} icon={Lock} accent="purple" />
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 glass rounded-xl p-5 space-y-3">
                <h2 className="text-lg font-semibold">Repository Audits</h2>
                <div className="divide-y divide-[#30363d] overflow-hidden max-h-96 overflow-y-auto">
                  {secReports.map((report) => {
                    return (
                      <div key={report.id} className="flex justify-between items-center py-3">
                        <div>
                          <p className="text-sm font-semibold">Report ID: {report.id.substring(0,8)}</p>
                          <p className="text-xs text-gray-400">Scanned at: {new Date(report.scanned_at).toLocaleString()}</p>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className={`px-2 py-1 rounded text-xs font-bold ${
                            report.risk_level === "critical" ? "bg-red-950 text-red-300 border border-red-900" :
                            report.risk_level === "high" ? "bg-orange-950 text-orange-300 border border-orange-900" :
                            report.risk_level === "medium" ? "bg-yellow-950 text-yellow-300 border border-yellow-900" :
                            "bg-green-950 text-green-300 border border-green-900"
                          }`}>
                            {report.risk_level.toUpperCase()}
                          </span>
                          <button
                            onClick={() => setSelectedReport(report)}
                            className="px-3 py-1 bg-[#21262d] hover:bg-[#30363d] rounded text-xs transition"
                          >
                            View details
                          </button>
                        </div>
                      </div>
                    );
                  })}
                  {secReports.length === 0 && <p className="text-xs text-gray-400 py-3">No scans completed. Trigger a scan from the repositories list or run sync.</p>}
                </div>
              </div>

              {/* Detail sidecard */}
              <div className="glass rounded-xl p-5 space-y-4">
                <h2 className="text-lg font-semibold">Audit Details</h2>
                {selectedReport ? (
                  <div className="space-y-3 text-sm">
                    <p><strong>Risk Rating:</strong> <span className="capitalize">{selectedReport.risk_level}</span></p>
                    <p><strong>Secrets Found:</strong> {selectedReport.secrets_found}</p>
                    <p><strong>Vulnerable Packages:</strong> {selectedReport.vulnerable_dependencies}</p>
                    <div className="border-t border-[#30363d] pt-3">
                      <p className="font-semibold mb-2 text-xs">FINDINGS LIST:</p>
                      <div className="space-y-2 max-h-48 overflow-y-auto">
                        {selectedReport.findings_json && selectedReport.findings_json.map((finding: any, idx: number) => (
                          <div key={idx} className="p-2 rounded bg-[#161b22] text-xs space-y-1 border border-[#30363d]">
                            <p className="font-bold text-[#58a6ff]">{finding.tool.toUpperCase()}</p>
                            <p className="text-gray-300">{finding.message}</p>
                            <p className="text-gray-500 font-mono text-[10px]">{finding.file}:{finding.line}</p>
                          </div>
                        ))}
                        {(!selectedReport.findings_json || selectedReport.findings_json.length === 0) && (
                          <p className="text-xs text-gray-400">No vulnerability findings recorded.</p>
                        )}
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-gray-400">Select a report from the table to inspect files, vulnerable dependencies, and secrets warnings.</p>
                )}
              </div>
            </div>
          </div>
        )}

        {/* CLUSTERING TAB */}
        {activeTab === "clustering" && (
          <div className="space-y-6">
            <div className="flex justify-between items-center">
              <h1 className="text-2xl font-bold">Clustering & Duplicate Detection</h1>
              <button
                onClick={runClustering}
                disabled={clusteringLoading}
                className="flex items-center gap-2 py-2 px-4 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition"
              >
                <Brain className="w-4 h-4" />
                {clusteringLoading ? "Analyzing..." : "Re-run Clustering Analysis"}
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Duplicates Warnings */}
              <div className="glass rounded-xl p-5 space-y-4">
                <h2 className="text-lg font-bold flex items-center gap-2">
                  <AlertTriangle className="text-yellow-500 w-5 h-5" /> Duplicate Repositories
                </h2>
                <p className="text-xs text-gray-400">Pairwise cosine similarities based on README + project file structures.</p>
                
                <div className="space-y-3">
                  {clusterData.duplicates && clusterData.duplicates.map((dup: any, idx: number) => (
                    <div key={idx} className="p-3 bg-yellow-950/20 border border-yellow-900/50 rounded-lg text-sm space-y-1">
                      <p className="font-semibold text-yellow-300">Potential Duplicate Detected</p>
                      <p className="text-xs text-gray-300">
                        <strong>{dup.duplicate_repo_name}</strong> is <strong>{(dup.similarity * 100).toFixed(1)}% similar</strong> to <strong>{dup.original_repo_name}</strong>.
                      </p>
                    </div>
                  ))}
                  {(!clusterData.duplicates || clusterData.duplicates.length === 0) && (
                    <p className="text-xs text-green-400 font-semibold">No duplicate repositories flagged. Your projects are highly unique!</p>
                  )}
                </div>
              </div>

              {/* KMeans Clusters */}
              <div className="glass rounded-xl p-5 space-y-4">
                <h2 className="text-lg font-bold flex items-center gap-2">
                  <Folder className="text-purple-400 w-5 h-5" /> AI Categories (KMeans Clusters)
                </h2>
                <p className="text-xs text-gray-400">Semantic grouping of repositories based on functionality, tech stack, and topics.</p>

                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {clusterData.clusters && clusterData.clusters.map((c: any, idx: number) => (
                    <div key={idx} className="p-4 bg-[#161b22] border border-[#30363d] rounded-lg">
                      <h3 className="font-semibold text-purple-300 mb-2">{c.label}</h3>
                      <ul className="space-y-1">
                        {c.repositories.map((repo: any, rIdx: number) => (
                          <li key={rIdx} className="text-xs text-gray-300 flex items-center gap-2">
                            <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />
                            {typeof repo === 'string' ? repo : repo.full_name}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* REPOSITORY DOCTOR TAB */}
        {activeTab === "doctor" && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Repository Doctor</h1>
            <p className="text-xs text-gray-400">Select a project to generate a code audit, strengths analysis, maturity rating, and actionable roadmap checklist.</p>

            <div className="flex gap-4">
              <select
                value={selectedRepoId}
                onChange={(e) => {
                  setSelectedRepoId(e.target.value);
                  checkExistingDoctorReport(e.target.value);
                }}
                className="bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm max-w-md w-full"
              >
                <option value="">Select a repository...</option>
                {clusterData.clusters && clusterData.clusters.flatMap((c: any) => c.repositories).map((repo: any) => (
                  <option key={repo.id || repo} value={repo.id || repo}>
                    {repo.full_name || repo}
                  </option>
                ))}
              </select>

              <button
                onClick={runDoctorDiagnostic}
                disabled={doctorLoading || !selectedRepoId}
                className="px-4 py-2 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm transition font-medium"
              >
                {doctorLoading ? "Diagnosing..." : "Run AI Diagnostics"}
              </button>
            </div>

            {doctorReport && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 glass rounded-xl p-6 space-y-4">
                  <div className="flex justify-between items-center">
                    <h2 className="text-xl font-bold">Diagnostic Report</h2>
                    <span className="px-3 py-1 bg-blue-950 text-blue-300 rounded text-xs font-semibold">
                      {doctorReport.maturity_level}
                    </span>
                  </div>

                  <div className="space-y-2">
                    <h3 className="font-semibold text-sm text-[#58a6ff]">PROJECT PURPOSE</h3>
                    <p className="text-sm text-gray-300">{doctorReport.purpose}</p>
                  </div>

                  <div className="space-y-2">
                    <h3 className="font-semibold text-sm text-[#58a6ff]">ARCHITECTURE AUDIT</h3>
                    <p className="text-sm text-gray-300 leading-relaxed">{doctorReport.architecture_review}</p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-4 bg-green-950/10 border border-green-900/30 rounded-lg">
                      <h4 className="font-bold text-xs text-green-400 mb-2">STRENGTHS</h4>
                      <ul className="text-xs space-y-1 list-disc list-inside">
                        {doctorReport.strengths_json.map((s: string, i: number) => <li key={i}>{s}</li>)}
                      </ul>
                    </div>

                    <div className="p-4 bg-red-950/10 border border-red-900/30 rounded-lg">
                      <h4 className="font-bold text-xs text-red-400 mb-2">WEAKNESSES</h4>
                      <ul className="text-xs space-y-1 list-disc list-inside">
                        {doctorReport.weaknesses_json.map((w: string, i: number) => <li key={i}>{w}</li>)}
                      </ul>
                    </div>
                  </div>
                </div>

                {/* Right col: Resume score and roadmap */}
                <div className="glass rounded-xl p-5 space-y-6">
                  <div className="text-center space-y-2">
                    <h3 className="font-semibold text-sm text-gray-400">Resume Value Score</h3>
                    <div className="text-4xl font-extrabold bg-gradient-to-r from-purple-400 to-blue-400 bg-clip-text text-transparent">
                      {doctorReport.resume_value_score} <span className="text-sm text-gray-500">/ 100</span>
                    </div>
                    <div className="w-full bg-[#161b22] h-2 rounded-full overflow-hidden">
                      <div className="bg-purple-500 h-full rounded-full" style={{ width: `${doctorReport.resume_value_score}%` }} />
                    </div>
                  </div>

                  <div className="space-y-3">
                    <h3 className="font-semibold text-xs text-gray-400 tracking-wider">SUGGESTED ROADMAP</h3>
                    <div className="space-y-2">
                      {doctorReport.suggested_roadmap_json.map((item: string, i: number) => (
                        <label key={i} className="flex items-start gap-3 p-2.5 rounded bg-[#161b22] hover:bg-[#21262d] transition text-xs cursor-pointer">
                          <input type="checkbox" className="mt-0.5 rounded border-[#30363d] bg-transparent text-purple-600 focus:ring-0" />
                          <span>{item}</span>
                        </label>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* PORTFOLIO TAB */}
        {activeTab === "portfolio" && (
          <div className="space-y-6">
            <div className="flex justify-between items-center">
              <h1 className="text-2xl font-bold">Resume & Gaps Analyzer</h1>
              <button
                onClick={downloadResume}
                disabled={resumeDownloading}
                className="flex items-center gap-2 py-2.5 px-4 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm transition font-medium"
              >
                <Download className="w-4 h-4" />
                {resumeDownloading ? "Exporting PDF..." : "Export Resume (PDF)"}
              </button>
            </div>

            {portfolioLoading && <div className="text-xs animate-pulse">Running Portfolio Audit...</div>}

            {portfolioData && (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 glass rounded-xl p-6 space-y-4">
                  <h2 className="text-lg font-bold text-[#58a6ff]">Portfolio Assessment</h2>
                  <p className="text-sm text-gray-300 leading-relaxed">{portfolioData.assessment}</p>

                  <div className="space-y-2 pt-2">
                    <h3 className="font-semibold text-sm text-[#58a6ff]">Portfolio Highlights</h3>
                    <ul className="space-y-1.5">
                      {portfolioData.project_highlights.map((h: string, idx: number) => (
                        <li key={idx} className="text-xs text-gray-300 flex items-start gap-2">
                          <Sparkles className="w-4 h-4 text-yellow-500 mt-0.5" />
                          <span>{h}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="glass rounded-xl p-5 space-y-4">
                  <h2 className="text-lg font-semibold">Gaps & Checklist</h2>
                  <div className="space-y-2">
                    {portfolioData.gaps.map((g: string, idx: number) => (
                      <div key={idx} className="p-3 rounded-lg bg-red-950/10 border border-red-900/30 text-xs">
                        <p className="font-bold text-red-400 mb-1">GAP DETECTED</p>
                        <p className="text-gray-300">{g}</p>
                      </div>
                    ))}
                  </div>

                  <div className="border-t border-[#30363d] pt-4 space-y-2">
                    <h3 className="font-semibold text-xs text-gray-400">IMPROVEMENT ACTION ITEMS</h3>
                    {portfolioData.suggestions.map((s: string, idx: number) => (
                      <label key={idx} className="flex items-start gap-2 text-xs">
                        <input type="checkbox" className="mt-0.5 rounded border-[#30363d]" />
                        <span className="text-gray-300">{s}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* WRAPPED TAB */}
        {activeTab === "wrapped" && (
          <div className="space-y-6 max-w-2xl mx-auto">
            <h1 className="text-2xl font-bold text-center">Git Wrapped Recap</h1>
            <p className="text-sm text-gray-400 text-center">Export a yearly shareable statistics summary and review your custom AI developer persona card.</p>

            <div className="flex justify-center gap-4">
              <input
                type="number"
                value={wrappedYear}
                onChange={(e) => setWrappedYear(parseInt(e.target.value))}
                className="bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm text-center w-28"
              />
              <button
                onClick={loadWrappedData}
                disabled={wrappedLoading}
                className="px-4 py-2 bg-purple-700 hover:bg-purple-800 text-white rounded-lg text-sm font-medium transition"
              >
                {wrappedLoading ? "Unwrapping..." : "Generate Wrapped"}
              </button>
            </div>

            {wrappedData && (
              <div className="relative rounded-2xl overflow-hidden border border-purple-500/30 bg-gradient-to-br from-[#1b103c] via-[#090b21] to-[#0a1931] p-8 shadow-2xl text-center space-y-6">
                <div className="absolute top-4 right-4 text-purple-400 font-bold tracking-widest text-lg opacity-40">
                  {wrappedData.year}
                </div>

                <div className="space-y-2">
                  <p className="text-xs uppercase tracking-widest text-purple-400">YOUR CODER PERSONA</p>
                  <h2 className="text-3xl font-extrabold bg-gradient-to-r from-purple-400 via-pink-400 to-blue-400 bg-clip-text text-transparent drop-shadow">
                    {wrappedData.persona}
                  </h2>
                </div>

                <div className="grid grid-cols-2 gap-4 py-4 max-w-md mx-auto">
                  <div className="p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50">
                    <p className="text-2xl font-black text-blue-400">{wrappedData.total_commits}</p>
                    <p className="text-[10px] uppercase text-gray-400">Total Commits</p>
                  </div>
                  <div className="p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50">
                    <p className="text-2xl font-black text-purple-400">{wrappedData.top_month}</p>
                    <p className="text-[10px] uppercase text-gray-400">Peak Month</p>
                  </div>
                  <div className="p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50">
                    <p className="text-2xl font-black text-green-400">{wrappedData.top_day}</p>
                    <p className="text-[10px] uppercase text-gray-400">Most Active Day</p>
                  </div>
                  <div className="p-4 bg-[#161b22]/50 rounded-xl border border-[#30363d]/50">
                    <p className="text-2xl font-black text-yellow-400">{wrappedData.overall_health_grade}</p>
                    <p className="text-[10px] uppercase text-gray-400">Health Grade</p>
                  </div>
                </div>

                <p className="text-sm text-gray-300 italic px-6 leading-relaxed">
                  "{wrappedData.summary_message}"
                </p>
              </div>
            )}
          </div>
        )}

        {/* CHAT TAB */}
        {activeTab === "chat" && (
          <div className="flex flex-col h-[calc(100vh-8rem)] glass rounded-xl overflow-hidden border border-[#30363d]">
            {/* Chat Header */}
            <div className="px-5 py-4 border-b border-[#30363d] bg-[#161b22] flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-purple-400" />
              <span className="font-bold">Portfolio Chat Assistant</span>
              <span className="text-[10px] text-gray-400 font-semibold px-2 py-0.5 bg-[#21262d] rounded">RAG Model Enabled</span>
            </div>

            {/* Chat Body */}
            <div className="flex-1 p-6 overflow-y-auto space-y-4 bg-[#0d1117]/80">
              {chatMessages.map((msg, i) => (
                <div key={i} className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}>
                  <div className={`max-w-lg p-3.5 rounded-2xl text-sm leading-relaxed border ${
                    msg.sender === "user" 
                      ? "bg-purple-600 text-white border-purple-700" 
                      : "bg-[#161b22] text-[#c9d1d9] border-[#30363d]"
                  }`}>
                    {msg.text}
                  </div>
                </div>
              ))}
              {chatLoading && (
                <div className="flex justify-start">
                  <div className="max-w-xs p-3 rounded-2xl bg-[#161b22] text-xs text-gray-400 border border-[#30363d] animate-pulse">
                    GitSense AI is searching codebase metrics...
                  </div>
                </div>
              )}
              <div ref={chatEndRef} />
            </div>

            {/* Chat Input */}
            <div className="p-4 border-t border-[#30363d] bg-[#161b22] flex gap-3">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
                placeholder="Ask e.g. Which repo is most mature? What vulnerabilities are present? How do I improve?"
                className="flex-1 bg-[#0d1117] border border-[#30363d] rounded-lg px-4 py-2.5 text-sm"
              />
              <button
                onClick={sendChatMessage}
                disabled={chatLoading}
                className="p-2.5 bg-purple-700 hover:bg-purple-800 text-white rounded-lg transition"
              >
                <Send className="w-5 h-5" />
              </button>
            </div>
          </div>
        )}

        {/* INTERVIEW TAB */}
        {activeTab === "interview" && (
          <div className="space-y-6 max-w-3xl mx-auto">
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <UserCheck className="w-6 h-6 text-purple-400" /> AI Mock Interview Coach
            </h1>

            {interviewStage === "setup" && (
              <div className="glass rounded-xl p-6 space-y-4">
                <p className="text-sm text-gray-400">Select one of your synced repositories to run a project-based mock technical interview. The Coach will query design choices, scalability, and code structure.</p>
                <div className="flex gap-4">
                  <select
                    value={interviewRepoId}
                    onChange={(e) => setInterviewRepoId(e.target.value)}
                    className="bg-[#161b22] border border-[#30363d] rounded-lg px-3 py-2 text-sm max-w-md w-full"
                  >
                    <option value="">Select a repository to interview on...</option>
                    {clusterData.clusters && clusterData.clusters.flatMap((c: any) => c.repositories).map((repo: any) => (
                      <option key={repo.id || repo} value={repo.id || repo}>
                        {repo.full_name || repo}
                      </option>
                    ))}
                  </select>

                  <button
                    onClick={startInterview}
                    disabled={interviewLoading || !interviewRepoId}
                    className="px-4 py-2 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition"
                  >
                    {interviewLoading ? "Starting..." : "Start Interview"}
                  </button>
                </div>
              </div>
            )}

            {interviewStage === "active" && (
              <div className="space-y-6">
                {/* Interview History */}
                <div className="space-y-4">
                  {interviewHistory.map((h, i) => (
                    <div key={i} className="p-4 rounded-xl border border-[#30363d] bg-[#161b22] space-y-2 text-sm">
                      <p className="font-bold text-[#58a6ff]">Candidate Answer</p>
                      <p className="text-gray-300 font-mono italic">"{h.content}"</p>
                      
                      <div className="pt-2 border-t border-[#30363d]/50 space-y-1">
                        <p className="text-xs text-yellow-400 font-bold">Interviewer Score: {h.score}/10</p>
                        <p className="text-xs text-gray-400"><strong>Feedback:</strong> {h.feedback}</p>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Active Question Box */}
                <div className="glass rounded-xl p-6 space-y-4 border border-purple-500/20">
                  <div className="flex items-center gap-2">
                    <Brain className="w-5 h-5 text-purple-400" />
                    <span className="font-semibold text-purple-300">Technical Interviewer</span>
                  </div>
                  <p className="text-sm leading-relaxed">{interviewQuestion}</p>

                  <div className="space-y-3 pt-3">
                    <textarea
                      rows={4}
                      value={interviewAnswer}
                      onChange={(e) => setInterviewAnswer(e.target.value)}
                      placeholder="Write your technical explanation here..."
                      className="w-full bg-[#0d1117] border border-[#30363d] rounded-lg p-3 text-sm focus:border-purple-500 focus:ring-0"
                    />
                    <button
                      onClick={respondInterview}
                      disabled={interviewLoading || !interviewAnswer.trim()}
                      className="w-full py-2.5 bg-purple-700 hover:bg-purple-800 disabled:opacity-50 text-white rounded-lg text-sm font-semibold transition"
                    >
                      {interviewLoading ? "Submitting response..." : "Submit Answer"}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {interviewStage === "finished" && (
              <div className="glass rounded-xl p-6 text-center space-y-4 border border-green-500/20">
                <UserCheck className="w-12 h-12 text-green-400 mx-auto" />
                <h2 className="text-xl font-bold text-green-400">Mock Interview Complete</h2>
                <p className="text-sm text-gray-300 leading-relaxed max-w-lg mx-auto">{interviewSummary}</p>
                
                <button
                  onClick={() => setInterviewStage("setup")}
                  className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-semibold transition mt-4"
                >
                  Start Another Interview
                </button>
              </div>
            )}
          </div>
        )}

      </div>
    </div>
  );
}
