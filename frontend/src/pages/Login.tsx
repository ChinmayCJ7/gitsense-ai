import { Github } from "lucide-react";

export default function Login() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="glass rounded-2xl p-10 max-w-md text-center space-y-6">
        <h1 className="text-3xl font-bold bg-gradient-accent bg-clip-text text-transparent">
          GitSense AI
        </h1>
        <p className="text-gray-400">
          Analyze, organize, secure, and level up your GitHub profile with AI.
        </p>
        <a
          href="/api/v1/auth/github/login"
          className="inline-flex items-center gap-2 bg-white text-black rounded-lg px-6 py-3 font-medium hover:opacity-90 transition"
        >
          <Github className="w-5 h-5" />
          Continue with GitHub
        </a>
      </div>
    </div>
  );
}
