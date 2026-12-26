import { createContext, useContext, useReducer, type ReactNode } from "react";
import {
  type Result,
  type Mode,
  type Model,
  ApiError,
} from "@newslens/api-client";
type State = {
  text: string;
  input: Mode;
  example: boolean;
  model?: Model;
  report?: { id: string; text: string; result: Result };
  error?: ApiError;
  loading: boolean;
  until: number;
};
const initial: State = {
  text: "",
  input: "article",
  example: false,
  loading: false,
  until: 0,
};
function useStore() {
  return useReducer(
    (state: State, patch: Partial<State>) => ({ ...state, ...patch }),
    initial,
  );
}
const Context = createContext<ReturnType<typeof useStore> | null>(null);
export function Provider({ children }: { children: ReactNode }) {
  return <Context.Provider value={useStore()}>{children}</Context.Provider>;
}
export function useAnalysis() {
  return useContext(Context)!;
}
