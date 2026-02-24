import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { TopologyDiagram } from "./TopologyDiagram";
import type { Resource } from "../../types";

describe("TopologyDiagram", () => {
  const defaultProps = {
    sourceRegion: "us-south",
    targetRegion: "us-east",
  };

  it("renders empty message when no resources", () => {
    render(
      <TopologyDiagram {...defaultProps} resources={[]} />,
    );

    expect(
      screen.getByText("No resources to display."),
    ).toBeInTheDocument();
  });

  it("renders source and target region labels", () => {
    const resources: Resource[] = [
      {
        id: "r-1",
        crn: "crn:vpc:1",
        name: "my-vpc",
        resource_type: "vpc",
        region: "us-south",
        vpc_id: "vpc-1",
        status: "active",
        application_id: "app-1",
        account_id: "acct-1",
      },
    ];

    render(
      <TopologyDiagram {...defaultProps} resources={resources} />,
    );

    expect(screen.getByText("us-south (Source)")).toBeInTheDocument();
    expect(screen.getByText("us-east (Target)")).toBeInTheDocument();
  });

  it("renders resource names on source side", () => {
    const resources: Resource[] = [
      {
        id: "r-1",
        crn: "crn:vsi:1",
        name: "web-server-1",
        resource_type: "vsi",
        region: "us-south",
        vpc_id: "vpc-1",
        status: "running",
        application_id: "app-1",
        account_id: "acct-1",
      },
      {
        id: "r-2",
        crn: "crn:subnet:1",
        name: "subnet-a",
        resource_type: "subnet",
        region: "us-south",
        vpc_id: "vpc-1",
        status: "available",
        application_id: "app-1",
        account_id: "acct-1",
      },
    ];

    render(
      <TopologyDiagram {...defaultProps} resources={resources} />,
    );

    expect(screen.getByText("web-server-1")).toBeInTheDocument();
    expect(screen.getByText("subnet-a")).toBeInTheDocument();
  });

  it("renders DR copies on target side with -dr suffix", () => {
    const resources: Resource[] = [
      {
        id: "r-1",
        crn: "crn:vsi:1",
        name: "web-server",
        resource_type: "vsi",
        region: "us-south",
        vpc_id: "vpc-1",
        status: "running",
        application_id: "app-1",
        account_id: "acct-1",
      },
    ];

    render(
      <TopologyDiagram {...defaultProps} resources={resources} />,
    );

    expect(screen.getByText("web-server-dr")).toBeInTheDocument();
    expect(screen.getByText("pending clone")).toBeInTheDocument();
  });

  it("renders resource type tags", () => {
    const resources: Resource[] = [
      {
        id: "r-1",
        crn: "crn:vpc:1",
        name: "main-vpc",
        resource_type: "vpc",
        region: "us-south",
        vpc_id: "vpc-1",
        status: "active",
        application_id: "app-1",
        account_id: "acct-1",
      },
    ];

    render(
      <TopologyDiagram {...defaultProps} resources={resources} />,
    );

    // VPC tags should appear on both source and target side
    const vpcTags = screen.getAllByText("VPC");
    expect(vpcTags.length).toBeGreaterThanOrEqual(2);
  });
});
