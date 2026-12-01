import { Navigate, Route, Routes } from "react-router";
import { AppShell } from "../components/layout/AppShell";
import { defaultSection } from "../domain/sections";
import { NotFound, PhoneLibraryPage, ProjectsPage, SettingsPage } from "../pages/LibraryPages";
import { WorkspacePage } from "../pages/Workspace";
import { referenceService } from "../services/reference-fixture";
import type { CalculationService } from "../services/calculation";
import { useDocumentTheme } from "./theme";

const workspace = `/workspace/${defaultSection}`;

export function App({ service = referenceService }: { service?: CalculationService }) {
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
