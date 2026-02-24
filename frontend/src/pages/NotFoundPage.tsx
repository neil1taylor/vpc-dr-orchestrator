import { EmptyState } from "../components/common/EmptyState";
import { useNavigate } from "react-router-dom";

export default function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <EmptyState
      title="Page not found"
      description="The page you're looking for doesn't exist."
      actionLabel="Go to Dashboard"
      onAction={() => navigate("/")}
    />
  );
}
