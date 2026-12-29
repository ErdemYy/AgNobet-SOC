"use client";

import { useSyncExternalStore } from "react";

import { isTabletAddress } from "./tablet";

const never = () => () => {};
/** Whether this page is shown on a paired tablet. Accounts, tablets, signing out and closing AğNöbet stay on the PC. */
export const useTabletDevice = () => useSyncExternalStore(never, () => isTabletAddress(window.location), () => false);
