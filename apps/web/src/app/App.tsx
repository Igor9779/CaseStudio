import { Navigate, Route, Routes } from "react-router";
import { AppShell } from "../components/layout/AppShell";
import { defaultSection } from "../domain/sections";
import { NotFound, PhoneLibraryPage, ProjectsPage, SettingsPage } from "../pages/LibraryPages";
import { WorkspacePage } from "../pages/Workspace";
import { httpCalculationService } from "../services/http-calculation";
import { referenceService } from "../services/reference-fixture";
import type { CalculationService } from "../services/calculation";
import { useDocumentTheme } from "./theme";

const workspace = `/workspace/${defaultSection}`;

const defaultService =
  import.meta.env.VITE_CASE_STUDIO_MODE === "local" ? httpCalculationService : referenceService;

export function App({ service = defaultService }: { service?: CalculationService }) {
  useDocumentTheme();
  return (
    <Routes>
      <Route element={<AppShell service={service} />}>
        <Route index element={<Navigate replace to={workspace} />} />
        <Route path="workspace" element={<Navigate replace to={workspace} />} />
        <Route path="workspace/:section" element={<WorkspacePage />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="phone-library" element={<PhoneLibraryPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
