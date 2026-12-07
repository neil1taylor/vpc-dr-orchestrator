import {
  ComposedModal,
  ModalHeader,
  ModalBody,
  StructuredListWrapper,
  StructuredListHead,
  StructuredListRow,
  StructuredListCell,
  StructuredListBody,
  Button,
  Tag,
  Tabs,
  TabList,
  Tab,
  TabPanels,
  TabPanel,
} from "@carbon/react";
import { Add } from "@carbon/icons-react";
import type { RunbookStepAction, RunbookStepCategory, RunbookStepEntry } from "../../types";

interface BuiltinStep {
  name: string;
  action: RunbookStepAction;
  description: string;
  category: RunbookStepCategory;
}

const BUILTIN_STEPS: BuiltinStep[] = [
  {
    name: "DNS Update",
    action: "dns_update",
    description: "Update DNS records to point to the target region endpoints.",
    category: "networking",
  },
  {
    name: "LB Activate",
    action: "lb_activate",
    description: "Activate load balancers in the target region and configure backend pools.",
    category: "networking",
  },
  {
    name: "Health Check",
    action: "health_check",
    description: "Run health checks against recovered resources to verify availability.",
    category: "validation",
  },
  {
    name: "Script (via Agent)",
    action: "script",
    description: "Execute a custom script on the DR Agent VSI in the target region.",
    category: "recovery",
  },
  {
    name: "Wait",
    action: "wait",
    description: "Pause execution for a specified duration before proceeding to the next step.",
    category: "control",
  },
  {
    name: "Approval Gate",
    action: "approval_gate",
    description: "Pause execution until manual approval is granted by an authorized user.",
    category: "control",
  },
  {
    name: "Notification",
    action: "notification",
    description: "Send a notification via configured channels (email, Slack, PagerDuty).",
    category: "notification",
  },
];

const CATEGORIES: { key: RunbookStepCategory; label: string }[] = [
  { key: "networking", label: "Networking" },
  { key: "validation", label: "Validation" },
  { key: "recovery", label: "Recovery" },
  { key: "notification", label: "Notification" },
  { key: "control", label: "Control" },
];

const CATEGORY_TAG_TYPE: Record<
  RunbookStepCategory,
  "blue" | "green" | "magenta" | "purple" | "teal"
> = {
  networking: "blue",
  validation: "green",
  recovery: "magenta",
  notification: "purple",
  control: "teal",
};

interface StepLibraryProps {
  open: boolean;
  onClose: () => void;
  onAddStep: (step: Omit<RunbookStepEntry, "order">) => void;
}

export function StepLibrary({ open, onClose, onAddStep }: StepLibraryProps) {
  const handleAdd = (step: BuiltinStep) => {
    onAddStep({
      step_id: crypto.randomUUID(),
      name: step.name,
      action: step.action,
      params: {},
    });
  };

  const renderStepList = (steps: BuiltinStep[]) => (
    <StructuredListWrapper>
      <StructuredListHead>
        <StructuredListRow head>
          <StructuredListCell head>Step</StructuredListCell>
          <StructuredListCell head>Description</StructuredListCell>
          <StructuredListCell head>Category</StructuredListCell>
          <StructuredListCell head />
        </StructuredListRow>
      </StructuredListHead>
      <StructuredListBody>
        {steps.map((step) => (
          <StructuredListRow key={step.action}>
            <StructuredListCell>
              <strong>{step.name}</strong>
            </StructuredListCell>
            <StructuredListCell>{step.description}</StructuredListCell>
            <StructuredListCell>
              <Tag type={CATEGORY_TAG_TYPE[step.category]} size="sm">
                {step.category}
              </Tag>
            </StructuredListCell>
            <StructuredListCell>
              <Button
                kind="ghost"
                size="sm"
                renderIcon={Add}
                iconDescription="Add step"
                onClick={() => handleAdd(step)}
              >
                Add
              </Button>
            </StructuredListCell>
          </StructuredListRow>
        ))}
      </StructuredListBody>
    </StructuredListWrapper>
  );

  return (
    <ComposedModal open={open} onClose={onClose} size="lg">
      <ModalHeader title="Step Library" label="Add a step to your runbook" />
      <ModalBody>
        <Tabs>
          <TabList aria-label="Step categories">
            <Tab>All</Tab>
            {CATEGORIES.map((cat) => (
              <Tab key={cat.key}>{cat.label}</Tab>
            ))}
          </TabList>
          <TabPanels>
            <TabPanel>{renderStepList(BUILTIN_STEPS)}</TabPanel>
            {CATEGORIES.map((cat) => (
              <TabPanel key={cat.key}>
                {renderStepList(BUILTIN_STEPS.filter((s) => s.category === cat.key))}
              </TabPanel>
            ))}
          </TabPanels>
        </Tabs>
      </ModalBody>
    </ComposedModal>
  );
}
