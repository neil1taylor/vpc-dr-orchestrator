import { ReactNode } from "react";
import { Content, Theme } from "@carbon/react";
import { TopNav } from "./TopNav";
import { SideNav } from "./SideNav";

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  return (
    <Theme theme="g100">
      <TopNav />
      <SideNav />
      <Content className="app-content">{children}</Content>
    </Theme>
  );
}
