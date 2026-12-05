// SPDX-License-Identifier: Apache-2.0
declare module "*.vue" {
  import type { DefineComponent } from "vue";
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>;
  export default component;
}

declare module "*.css";
declare module "@genai-cities/genie-ui/theme.css";
