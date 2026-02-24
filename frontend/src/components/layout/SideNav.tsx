import {
  SideNav as CarbonSideNav,
  SideNavItems,
  SideNavLink,
} from "@carbon/react";
import {
  Dashboard,
  Application,
  Restart,
  TaskComplete,
  Report,
  WarningAlt,
  Settings,
  ListChecked,
  GroupPresentation,
} from "@carbon/icons-react";
import { useNavigate, useLocation } from "react-router-dom";

export function SideNav() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <CarbonSideNav aria-label="Side navigation" isRail>
      <SideNavItems>
        <SideNavLink
          renderIcon={Dashboard}
          onClick={() => navigate("/")}
          isActive={location.pathname === "/"}
        >
          Dashboard
        </SideNavLink>
        <SideNavLink
          renderIcon={Application}
          onClick={() => navigate("/applications")}
          isActive={location.pathname.startsWith("/applications")}
        >
          Applications
        </SideNavLink>
        <SideNavLink
          renderIcon={Restart}
          onClick={() => navigate("/recover")}
          isActive={location.pathname === "/recover"}
        >
          Recovery
        </SideNavLink>
        <SideNavLink
          renderIcon={TaskComplete}
          onClick={() => navigate("/test")}
          isActive={location.pathname === "/test"}
        >
          DR Tests
        </SideNavLink>
        <SideNavLink
          renderIcon={Report}
          onClick={() => navigate("/reports")}
          isActive={location.pathname === "/reports"}
        >
          Reports
        </SideNavLink>
        <SideNavLink
          renderIcon={WarningAlt}
          onClick={() => navigate("/alerts")}
          isActive={location.pathname === "/alerts"}
        >
          Alerts
        </SideNavLink>
        <SideNavLink
          renderIcon={ListChecked}
          onClick={() => navigate("/runbooks")}
          isActive={location.pathname === "/runbooks"}
        >
          Runbooks
        </SideNavLink>
        <SideNavLink
          renderIcon={GroupPresentation}
          onClick={() => navigate("/msp")}
          isActive={location.pathname === "/msp"}
        >
          MSP
        </SideNavLink>
        <SideNavLink
          renderIcon={Settings}
          onClick={() => navigate("/settings")}
          isActive={location.pathname === "/settings"}
        >
          Settings
        </SideNavLink>
      </SideNavItems>
    </CarbonSideNav>
  );
}
