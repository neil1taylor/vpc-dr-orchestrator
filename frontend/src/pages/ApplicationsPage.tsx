import { useState } from "react";
import { Button, Grid, Column, Pagination, InlineLoading, Modal } from "@carbon/react";
import { Add, Search } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { ApplicationCard } from "../components/applications/ApplicationCard";
import { CreateApplicationModal } from "../components/applications/CreateApplicationModal";
import { DiscoveryPanel } from "../components/discovery/DiscoveryPanel";
import { useApplications } from "../hooks/useApplications";

export default function ApplicationsPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(12);
  const [modalOpen, setModalOpen] = useState(false);
  const [discoveryOpen, setDiscoveryOpen] = useState(false);

  const { data, isLoading } = useApplications(page, pageSize);

  return (
    <>
      <PageHeader
        title="Applications"
        subtitle="Protected application groups"
        actions={
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <Button kind="tertiary" renderIcon={Search} onClick={() => setDiscoveryOpen(true)}>
              Discover Resources
            </Button>
            <Button renderIcon={Add} onClick={() => setModalOpen(true)}>
              Create Application
            </Button>
          </div>
        }
      />

      {isLoading && <InlineLoading description="Loading applications..." />}

      {data && data.items.length === 0 && (
        <EmptyState
          title="No applications yet"
          description="Create your first application group to begin protecting workloads."
          actionLabel="Create Application"
          onAction={() => setModalOpen(true)}
        />
      )}

      {data && data.items.length > 0 && (
        <>
          <Grid narrow>
            {data.items.map((app) => (
              <Column key={app.id} lg={5} md={4} sm={4} style={{ marginBottom: "1rem" }}>
                <ApplicationCard application={app} />
              </Column>
            ))}
          </Grid>

          {data.total > pageSize && (
            <Pagination
              totalItems={data.total}
              page={page}
              pageSize={pageSize}
              pageSizes={[12, 24, 48]}
              onChange={({
                page: newPage,
                pageSize: newSize,
              }: {
                page: number;
                pageSize: number;
              }) => {
                setPage(newPage);
                setPageSize(newSize);
              }}
              style={{ marginTop: "1rem" }}
            />
          )}
        </>
      )}

      <CreateApplicationModal open={modalOpen} onClose={() => setModalOpen(false)} />

      <Modal
        open={discoveryOpen}
        onRequestClose={() => setDiscoveryOpen(false)}
        modalHeading="Discover VPC Resources"
        passiveModal
        size="lg"
      >
        <DiscoveryPanel />
      </Modal>
    </>
  );
}
