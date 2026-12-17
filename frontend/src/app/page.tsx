import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { ChatWorkspace } from "@/components/chat/ChatWorkspace";

export default function HomePage() {
  return (
    <ProtectedRoute>
      <ChatWorkspace />
    </ProtectedRoute>
  );
}
