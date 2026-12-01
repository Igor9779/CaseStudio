import { Monitor, Moon, Smartphone, Sun } from "lucide-react";
import { Link } from "react-router";
import { defaultSection } from "../domain/sections";
import { useConfiguration } from "../stores/configuration";
import { useAppSettings } from "../stores/settings";
import { SegmentedControl } from "../components/ui/controls";
import { Badge, EmptyState, SectionHeader } from "../components/ui/presentation";

const workspace = `/workspace/${defaultSection}`;
const themes = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
] as const;

export function ProjectsPage() {
  return (
    <>
      <SectionHeader title="Projects" description="Manage case configurations." />
      <EmptyState title="Project library planned">
        <p>The reference workspace is available for inspection.</p>
        <Link className="button button-primary" to={workspace}>
          Open reference workspace
        </Link>
      </EmptyState>
    </>
  );
}

export function PhoneLibraryPage() {
  const library = useConfiguration((state) => state.library);
  return (
    <>
      <SectionHeader
        title="Phone Library"
        description="Versioned device profiles from the local library."
      />
      {library && (
        <section className="panel phone-library-panel" aria-label="Available phone profiles">
          <div className="phone-tile-icon">
            <Smartphone size={24} aria-hidden="true" />
          </div>
          <div>
            <h2>{library.profile.identity.modelName}</h2>
            <p>
              {library.profile.identity.manufacturer} · {library.profile.identity.id}@
              {library.profile.profileRevision}
            </p>
          </div>
          <Badge tone="info">Pinned profile</Badge>
          <Link className="button button-secondary" to="/workspace/phone-profile">
            View profile
          </Link>
        </section>
      )}
    </>
  );
}

export function SettingsPage() {
  const theme = useAppSettings((state) => state.theme);
  const setTheme = useAppSettings((state) => state.setTheme);
  const icons = { light: Sun, dark: Moon, system: Monitor };
  const Icon = icons[theme];
  return (
    <>
      <SectionHeader title="Settings" description="Preferences for this browser." />
      <section className="panel settings-panel">
        <div className="panel-action-row">
          <div className="settings-label">
            <Icon size={19} aria-hidden="true" />
            <div>
              <h2>Appearance</h2>
              <p className="muted">Choose a theme or follow system preferences.</p>
            </div>
          </div>
          <SegmentedControl
            label="Appearance theme"
            options={themes}
            value={theme}
            onChange={setTheme}
          />
        </div>
      </section>
    </>
  );
}

export function NotFound() {
  return (
    <>
      <SectionHeader title="Page not found" />
      <EmptyState title="This route is unavailable">
        <Link className="button button-secondary" to={workspace}>
          Return to workspace
        </Link>
      </EmptyState>
    </>
  );
}
