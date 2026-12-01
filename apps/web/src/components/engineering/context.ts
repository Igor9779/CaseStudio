import { createContext, useContext } from "react";
import type { EngineeringIndex, Selection } from "../../domain/engineering";

export const EngineeringContext = createContext<EngineeringIndex | null>(null);
export const InspectionContext = createContext<Selection | null>(null);

export const useEngineeringIndex = () => useContext(EngineeringContext);
export const useInspection = () => useContext(InspectionContext);
