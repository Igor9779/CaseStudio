import {
  Box,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  Database,
  FlaskConical,
  LockKeyhole,
  Menu,
  Monitor,
  Moon,
  Ruler,
  Boxes,
  Search,
  PanelLeft,
  PanelRight,
  Plug,
  Settings2,
  Sun,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import { Link, NavLink, Outlet, useLocation, useMatch, useSearchParams } from "react-router";
import {
  findingLabels,
  findingStatus,
  measurements,
  nameOf,
  readinessStatus,
} from "../../domain/display";
import { defaultSection, isSectionId, sectionIds, sections } from "../../domain/sections";
import { buildEngineeringIndex, readSelection } from "../../domain/engineering";
import { EngineeringContext, InspectionContext } from "../engineering/context";
import { EntityInspector } from "../engineering/EntityInspector";
import { GlobalSearch } from "../engineering/GlobalSearch";
import { DraftToolbar } from "../engineering/DraftToolbar";
import { createDraftPolicy } from "../../domain/configuration-draft";
import { useEngineeringDraft } from "../../stores/engineering-draft";
import { isCurrentFusionBuild, useFusionBuilds } from "../../stores/fusion-builds";
import { isLiveService } from "../../services/http-calculation";
import {
  useLiveCalculation,
  useWorkspacePlan,
  connectionLabel,
} from "../../stores/live-calculation";
import type { CalculationService } from "../../services/calculation";
import {
  selectCurrentPlan,
  selectDraftChanged,
  useConfiguration,
} from "../../stores/configuration";
import { isTheme, useAppSettings } from "../../stores/settings";
import { useWorkspace } from "../../stores/workspace";
import { Button, Dialog, IconButton, Select } from "../ui/controls";
import { MeasurementRow } from "../ui/data-rows";
import { Badge, ErrorState, LoadingState, Separator, StatusIndicator } from "../ui/presentation";

const base = `/workspace/${defaultSection}`;

function ThemeSelect() {
  const theme = useAppSettings((state) => state.theme);
  const setTheme = useAppSettings((state) => state.setTheme);
  const icons = { light: Sun, dark: Moon, system: Monitor };
  const Icon = icons[theme];
  return (
    <div className="theme-picker">
      <Icon size={16} aria-hidden="true" />
      <Select
        aria-label="Theme"
        value={theme}
        onChange={(event) => {
          if (isTheme(event.currentTarget.value)) setTheme(event.currentTarget.value);
        }}
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </Select>
    </div>
  );
}

function TopBar({
  onAbout,
  onSearch,
  menuRef,
  live,
}: {
  onAbout: () => void;
  onSearch: () => void;
  menuRef: RefObject<HTMLButtonElement | null>;
  live: boolean;
}) {
  const connection = useLiveCalculation((state) => state.connection);
  const providerLabel = live ? connectionLabel(connection) + " · Local API" : "Fixture mode";
  const toggleNavigation = useWorkspace((state) => state.toggleNavigation);
  const navHidden = useWorkspace((state) => state.navigationHidden);
  const navOpen = useWorkspace((state) => state.navigationOpen);
  const inspectorHidden = useWorkspace((state) => state.inspectorHidden);
  const toggleInspector = useWorkspace((state) => state.toggleInspector);
  return (
    <header className="topbar">
      <div className="topbar-start">
        <button
          type="button"
          className="button button-quiet icon-button nav-mobile-button"
          ref={menuRef}
          aria-label="Toggle workspace navigation"
          aria-controls="workspace-nav"
          aria-expanded={navOpen}
          onClick={() => toggleNavigation(true)}
        >
          <Menu size={20} aria-hidden="true" />
        </button>
        <Link to={base} className="brand" aria-label="Case Studio home">
          <span className="brand-icon">
            <Box size={21} strokeWidth={1.9} aria-hidden="true" />
          </span>
          <span>Case Studio</span>
        </Link>
        <div className="top-divider" />
        <nav className="top-navigation" aria-label="Application">
          <NavLink to="/workspace">Workspace</NavLink>
          <NavLink to="/projects">Projects</NavLink>
          <NavLink to="/phone-library">Phone Library</NavLink>
        </nav>
      </div>
      <div className="topbar-actions">
        <Button
          className="global-search-trigger"
          aria-label="Search workspace"
          title="Search workspace (⌘K / Ctrl+K)"
          onClick={onSearch}
        >
          <Search size={16} aria-hidden="true" />
          <span>Search</span>
          <kbd aria-hidden="true">⌘K</kbd>
        </Button>
        <Button className="fixture-button" aria-label={providerLabel} onClick={onAbout}>
          <Database size={14} aria-hidden="true" />
          <span className="fixture-label-wide">{providerLabel}</span>
          <span className="fixture-label-short" aria-hidden="true">
            {live ? connectionLabel(connection) : "Fixture"}
          </span>
        </Button>
        <ThemeSelect />
        <div className="top-divider" />
        <NavLink
          className="button button-quiet icon-button"
          to="/settings"
          aria-label="Settings"
          title="Settings"
        >
          <Settings2 size={19} />
        </NavLink>
        <IconButton
          label="Toggle inspector"
          aria-controls="workspace-inspector"
          aria-expanded={!inspectorHidden}
          onClick={toggleInspector}
        >
          <PanelRight size={18} />
        </IconButton>
        <span className="desktop-panel-toggle">
          <IconButton
            label="Toggle desktop navigation"
            aria-controls="workspace-nav"
            aria-expanded={!navHidden}
            onClick={() => toggleNavigation(false)}
          >
            <PanelLeft size={18} />
          </IconButton>
        </span>
      </div>
    </header>
  );
}

function ProjectBar() {
  const { source } = useWorkspacePlan();
  const project = useConfiguration((state) => state.library);
  const match = useMatch("/workspace/:section");
  const current = match?.params.section;
  const currentName = isSectionId(current)
    ? sections[current].name
    : current === "measurements" || current === "components"
      ? nameOf(current)
      : null;
  return (
    <div className="projectbar">
      <div className="project-breadcrumb">
        <ClipboardList size={16} aria-hidden="true" />
        <Link to={base} className="project-name">
          {project
            ? source === "reference"
              ? "iPhone 16 — V6.4"
              : "iPhone 16 — Draft"
            : "Reference workspace"}
        </Link>
        {currentName && (
          <>
            <ChevronRight size={14} aria-hidden="true" />
            <span className="current-crumb">{currentName}</span>
          </>
        )}
      </div>
      {project && (
        <div className="project-badges">
          {source === "reference" && <span className="mobile-fixture-badge">Fixture</span>}
          <span className="project-device">
            <LockKeyhole size={13} aria-hidden="true" />
            {project.profile.identity.modelName}
          </span>
          {source === "reference" && project.configuration.reference?.mode === "experimental" && (
            <Badge tone="warning">
              <FlaskConical size={13} aria-hidden="true" />
              Experimental
            </Badge>
          )}
        </div>
      )}
    </div>
  );
}

function Navigation({ onClose }: { onClose: () => void }) {
  const mobileOpen = useWorkspace((state) => state.navigationOpen);
  return (
    <aside
      className="workspace-navigation"
      id="workspace-nav"
      data-open={mobileOpen}
      aria-label="Workspace navigation"
    >
      <nav aria-label="Design sections">
        {(["design", "review"] as const).map((group) => (
          <div key={group} className="nav-group">
            <h2>{group === "design" ? "DESIGN" : "REVIEW & OUTPUT"}</h2>
            {sectionIds
              .filter((id) => sections[id].group === group)
              .map((id) => {
                const { icon: Icon, name } = sections[id];
                return (
                  <NavLink
                    className="section-link"
                    key={id}
                    to={`/workspace/${id}`}
                    onClick={onClose}
                  >
                    <Icon size={17} strokeWidth={1.7} aria-hidden="true" />
                    <span>{name}</span>
                  </NavLink>
                );
              })}
          </div>
        ))}
        <div className="nav-group">
          <h2>EXPLORERS</h2>
          <NavLink className="section-link" to="/workspace/measurements" onClick={onClose}>
            <Ruler size={17} aria-hidden="true" />
            <span>Measurements</span>
          </NavLink>
          <NavLink className="section-link" to="/workspace/components" onClick={onClose}>
            <Boxes size={17} aria-hidden="true" />
            <span>Components</span>
          </NavLink>
        </div>
      </nav>
      <div className="nav-bottom">
        <NavLink to="/projects" onClick={onClose}>
          Projects
        </NavLink>
        <NavLink to="/phone-library" onClick={onClose}>
          Phone Library
        </NavLink>
        <span className="local-workspace">
          <Database size={14} aria-hidden="true" /> Local workspace
        </span>
      </div>
    </aside>
  );
}

function Inspector() {
  const workspace = useWorkspacePlan();
  const { plan, source } = workspace;
  const build = useFusionBuilds((state) => state.last);
  const library = useConfiguration((state) => state.library);
  const calculation = useConfiguration((state) => state.calculation);
  const changed = useConfiguration(selectDraftChanged);
  const hidden = useWorkspace((state) => state.inspectorHidden);
  if (hidden) return null;
  const keyDimensions = plan
    ? measurements(plan, ["body.width", "body.height", "body.backThickness", "body.wallThickness"])
    : [];
  const readiness = plan?.readiness;
  const imported = isCurrentFusionBuild(build, workspace) ? build.report : null;
  const bodyBRep =
    findingStatus[imported?.type === "FusionNativeBodyReport" ? imported.nativeBRep : "notRun"];
  const findingRows = [
    "keepout.dielectricThickness",
    "optics.flash.rear-flash",
    "verification.brep",
    "verification.fit",
    "verification.rf",
  ].flatMap((id) => plan?.validation.records.filter(({ result }) => result.checkId === id) ?? []);
  return (
    <aside className="inspector" id="workspace-inspector" aria-label="Workspace inspector">
      <div className="inspector-title">
        <SlidersIcon />
        <h2>Inspector</h2>
      </div>
      <section className="inspector-section">
        <h3>Configuration Summary</h3>
        <dl>
          <div>
            <dt>Device</dt>
            <dd>{library?.profile.identity.modelName ?? "—"}</dd>
          </div>
          <div>
            <dt>Template</dt>
            <dd>{library ? nameOf(library.template.id) : "—"}</dd>
          </div>
          <div>
            <dt>Data source</dt>
            <dd>
              {source === "current"
                ? "Current calculation"
                : source === "previous"
                  ? "Previous calculation"
                  : library?.configuration.reference
                    ? "V6.4 Experimental"
                    : "—"}
            </dd>
          </div>
          <div>
            <dt>Parameter access</dt>
            <dd>
              <LockKeyhole size={12} aria-hidden="true" />
              Read only
            </dd>
          </div>
        </dl>
      </section>
      <Separator />
      <section className="inspector-section">
        <h3>Key Measurements</h3>
        {keyDimensions.length ? (
          <table className="inspector-measurements" aria-label="Key measurements">
            <tbody>
              {keyDimensions.map((row) => (
                <MeasurementRow key={row.id} measurement={row} />
              ))}
            </tbody>
          </table>
        ) : (
          <p className="muted">No current measurements</p>
        )}
      </section>
      <Separator />
      {readiness && (
        <section className="inspector-section engineering-summary">
          <h3>Engineering Status</h3>
          <dl>
            <div>
              <dt>Engineering</dt>
              <dd>
                <Badge tone={readinessStatus[readiness.engineering].tone}>
                  {readinessStatus[readiness.engineering].label}
                </Badge>
              </dd>
            </div>
            <div>
              <dt>Geometry</dt>
              <dd>
                <Badge tone={readinessStatus[readiness.geometry].tone}>
                  {readinessStatus[readiness.geometry].label}
                </Badge>
              </dd>
            </div>
            <div>
              <dt>TPU base body BRep</dt>
              <dd>
                <Badge tone={bodyBRep.tone}>{bodyBRep.label}</Badge>
              </dd>
            </div>
            {findingRows.map(({ result, evidence }) => {
              const status = findingStatus[evidence.status];
              return (
                <div key={result.checkId}>
                  <dt>{findingLabels[result.checkId] ?? nameOf(result.checkId)}</dt>
                  <dd>
                    <Badge tone={status.tone}>{status.label}</Badge>
                  </dd>
                </div>
              );
            })}
            <div>
              <dt>Production</dt>
              <dd>
                <Badge tone={readinessStatus[readiness.production].tone}>
                  {readinessStatus[readiness.production].label}
                </Badge>
              </dd>
            </div>
          </dl>
          <Link className="text-link" to="/workspace/validation">
            View validation <ChevronRight size={15} aria-hidden="true" />
          </Link>
        </section>
      )}
      <Separator />
      <section className="inspector-section">
        <h3>Calculation Status</h3>
        <div aria-live="polite">
          {calculation === "pending" ? (
            <StatusIndicator tone="info">Loading snapshot</StatusIndicator>
          ) : calculation === "stale" || (changed && !plan) ? (
            <StatusIndicator tone="warning">Result outdated</StatusIndicator>
          ) : calculation === "error" ? (
            <StatusIndicator tone="danger">Load failed</StatusIndicator>
          ) : readiness?.calculation === "partial" ? (
            <StatusIndicator tone="warning">Partial result</StatusIndicator>
          ) : readiness?.calculation === "failed" ? (
            <StatusIndicator tone="danger">Calculation failed</StatusIndicator>
          ) : readiness ? (
            <StatusIndicator tone={source === "previous" ? "warning" : "info"}>
              {source === "current"
                ? "Calculated"
                : source === "previous"
                  ? "Stale result"
                  : "Archived calculation"}
            </StatusIndicator>
          ) : (
            <StatusIndicator tone="neutral">Idle</StatusIndicator>
          )}
        </div>
        {plan && (
          <p className="inspector-footnote">
            GeometryPlan {plan.schemaVersion} ·{" "}
            {source === "reference" ? "reference fixture" : "Python pipeline"}
          </p>
        )}
      </section>
    </aside>
  );
}

function SlidersIcon() {
  return <Settings2 size={15} strokeWidth={1.75} aria-hidden="true" />;
}

function StatusBar({ live }: { live: boolean }) {
  const { plan, source } = useWorkspacePlan();
  const connection = useLiveCalculation((state) => state.connection);
  const changed = useConfiguration(selectDraftChanged);
  const loaded = useConfiguration((state) => Boolean(state.library));
  return (
    <footer className="statusbar" aria-label="Connection and version status">
      <span>
        <Box size={13} aria-hidden="true" />
        Case Studio {__APP_VERSION__}
      </span>
      <span>GeometryPlan {plan?.schemaVersion ?? "—"}</span>
      <span className="footer-config">
        <LockKeyhole size={12} aria-hidden="true" />
        {source === "current"
          ? "Calculated configuration"
          : source === "previous"
            ? "Stale result"
            : changed
              ? "Draft changed"
              : loaded
                ? "Reference configuration"
                : "Configuration pending"}
      </span>
      <span className="statusbar-spacer" />
      <span>
        <Database size={13} aria-hidden="true" />
        Calculation service: {live ? connectionLabel(connection).toLowerCase() : "disconnected"}
      </span>
      <span>
        <Plug size={13} aria-hidden="true" />
        Fusion: disconnected
      </span>
    </footer>
  );
}

export function AppShell({ service }: { service: CalculationService }) {
  const [about, setAbout] = useState(false);
  const [search, setSearch] = useState(false);
  const navOpen = useWorkspace((state) => state.navigationOpen);
  const navHidden = useWorkspace((state) => state.navigationHidden);
  const closeNavigation = useWorkspace((state) => state.closeNavigation);
  const menuRef = useRef<HTMLButtonElement>(null);
  const library = useConfiguration((state) => state.library);
  const phase = useConfiguration((state) => state.calculation);
  const issue = useConfiguration((state) => state.issue);
  const load = useConfiguration((state) => state.load);
  const calculate = useConfiguration((state) => state.calculate);
  const reference = useConfiguration(selectCurrentPlan);
  const { plan: currentPlan, result } = useWorkspacePlan();
  const live = isLiveService(service) ? service : null;
  useEffect(() => {
    if (!live) return;
    const controller = new AbortController();
    const check = () => {
      void useLiveCalculation.getState().check(live, controller.signal);
    };
    check();
    const timer = setInterval(check, 5000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [live]);
  const location = useLocation();
  const [query, setQuery] = useSearchParams();
  const index = useMemo(
    () => (library && currentPlan ? buildEngineeringIndex(library, currentPlan) : null),
    [library, currentPlan],
  );
  const draftPolicy = useMemo(
    () => (library && reference ? createDraftPolicy(library, reference) : null),
    [library, reference],
  );
  useEffect(() => {
    if (draftPolicy) useEngineeringDraft.getState().mount(draftPolicy);
  }, [draftPolicy]);
  const renderedJob = result?.job.id;
  useEffect(() => {
    if (renderedJob) useLiveCalculation.getState().recordRender(renderedJob);
  }, [renderedJob]);
  const candidate = useMemo(() => readSelection(query), [query]);
  const selection = candidate && index?.has(candidate) ? candidate : null;
  const selectedKey = selection ? selection.kind + ":" + selection.id : null;
  const showInspector = useWorkspace((state) => state.showInspector);
  const inspectorHidden = useWorkspace((state) => state.inspectorHidden);
  const main = useRef<HTMLElement>(null);
  const closeInspector = () => {
    setQuery(
      (previous) => {
        const next = new URLSearchParams(previous);
        next.delete("inspect");
        next.delete("id");
        return next;
      },
      { replace: true },
    );
  };

  useEffect(() => {
    if (selectedKey) showInspector();
  }, [selectedKey, showInspector]);
  useEffect(() => {
    if (!query.has("inspect") && !query.has("id")) return;
    const requested = readSelection(query);
    if (phase === "stale" || (index && (!requested || !index.has(requested)))) {
      const next = new URLSearchParams(query);
      next.delete("inspect");
      next.delete("id");
      setQuery(next, { replace: true });
    }
  }, [index, phase, query, setQuery]);
  useEffect(() => {
    if (main.current) main.current.scrollTop = 0;
  }, [location.pathname]);
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k" && !about) {
        event.preventDefault();
        setSearch(true);
      }
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [about]);

  useEffect(() => {
    void load(service);
  }, [load, service]);
  useEffect(() => {
    if (!navOpen) return;
    const nav = document.getElementById("workspace-nav");
    const firstLink = nav?.querySelector<HTMLAnchorElement>("a");
    const activeLink = nav?.querySelector<HTMLAnchorElement>('[aria-current="page"]');
    (activeLink ?? firstLink)?.focus();
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        closeNavigation();
        menuRef.current?.focus();
      }
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [closeNavigation, navOpen]);

  const workspaceRoute = location.pathname.startsWith("/workspace/");

  return (
    <EngineeringContext.Provider value={index}>
      <InspectionContext.Provider value={selection}>
        <div className="app-shell">
          <a className="skip-link" href="#workspace-main">
            Skip to workspace
          </a>
          <TopBar
            onAbout={() => setAbout(true)}
            onSearch={() => setSearch(true)}
            menuRef={menuRef}
            live={Boolean(live)}
          />
          <ProjectBar />
          {index && workspaceRoute && <DraftToolbar index={index} service={live} />}
          <div className="workspace-grid" data-nav-hidden={navHidden}>
            <Navigation onClose={closeNavigation} />
            {navOpen && (
              <button
                className="nav-backdrop"
                type="button"
                aria-label="Close workspace navigation"
                onClick={() => {
                  closeNavigation();
                  menuRef.current?.focus();
                }}
              />
            )}
            <main className="work-area" ref={main} id="workspace-main" tabIndex={-1}>
              {phase === "pending" && workspaceRoute && !currentPlan && (
                <LoadingState title="Loading reference snapshot…" />
              )}
              {phase === "error" && issue && (
                <ErrorState title="Reference data could not be loaded">
                  <p data-message-key={issue.messageKey}>{issue.detail}</p>
                  <Button
                    onClick={() => {
                      void (library ? calculate(service) : load(service));
                    }}
                  >
                    Retry loading
                  </Button>
                </ErrorState>
              )}
              <Outlet />
            </main>
            {index && selection && !inspectorHidden ? (
              <>
                <button
                  className="entity-backdrop"
                  type="button"
                  tabIndex={-1}
                  aria-label="Dismiss inspector"
                  onClick={closeInspector}
                />
                <EntityInspector index={index} selection={selection} onClose={closeInspector} />
              </>
            ) : (
              <Inspector />
            )}
          </div>
          <StatusBar live={Boolean(live)} />
          <Dialog
            open={about}
            title={live ? "Local calculation service" : "Reference data source"}
            onClose={() => setAbout(false)}
          >
            <p>
              <CircleHelp size={17} aria-hidden="true" />
              {live
                ? "The local API runs the Python pipeline for engineering drafts. The archive remains available as reference."
                : "This workspace loads the pinned iPhone 16 V6.4 Experimental GeometryPlan."}
            </p>
            {currentPlan && (
              <dl className="reference-details">
                <div>
                  <dt>Engine</dt>
                  <dd>{currentPlan.engineVersion}</dd>
                </div>
                <div>
                  <dt>Source</dt>
                  <dd>{currentPlan.provenance.archivedBinding ?? "Local Python pipeline"}</dd>
                </div>
                <div>
                  <dt>Result SHA-256</dt>
                  <dd className="digits">{currentPlan.identity.resultSha256}</dd>
                </div>
              </dl>
            )}
            {live ? (
              <p>Fusion is disconnected.</p>
            ) : (
              <p>Live calculation and Fusion are disconnected.</p>
            )}
          </Dialog>
          <GlobalSearch open={search} onClose={() => setSearch(false)} />
        </div>
      </InspectionContext.Provider>
    </EngineeringContext.Provider>
  );
}
