import {
  Header,
  HeaderName,
  HeaderNavigation,
  HeaderMenuItem,
  HeaderGlobalBar,
  HeaderGlobalAction,
} from "@carbon/react";
import { Notification, UserAvatar } from "@carbon/icons-react";
import { useNavigate } from "react-router-dom";

export function TopNav() {
  const navigate = useNavigate();

  return (
    <Header aria-label="IBM Cloud DR Orchestrator">
      <HeaderName href="/" prefix="IBM Cloud">
        DR Orchestrator
      </HeaderName>
      <HeaderNavigation aria-label="Main navigation">
        <HeaderMenuItem onClick={() => navigate("/applications")}>Applications</HeaderMenuItem>
        <HeaderMenuItem onClick={() => navigate("/reports")}>Reports</HeaderMenuItem>
        <HeaderMenuItem onClick={() => navigate("/settings")}>Settings</HeaderMenuItem>
      </HeaderNavigation>
      <HeaderGlobalBar>
        <HeaderGlobalAction aria-label="Notifications" onClick={() => navigate("/alerts")}>
          <Notification size={20} />
        </HeaderGlobalAction>
        <HeaderGlobalAction aria-label="User" onClick={() => navigate("/settings")}>
          <UserAvatar size={20} />
        </HeaderGlobalAction>
      </HeaderGlobalBar>
    </Header>
  );
}
