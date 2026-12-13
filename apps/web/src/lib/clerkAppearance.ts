/**
 * Shared Clerk appearance matched to the ProspectLens design tokens
 * (void black surfaces, bone text, square corners). Applied to
 * ClerkProvider, SignIn/SignUp, and UserButton so auth UI never
 * introduces the default light theme.
 */
export const clerkAppearance = {
  variables: {
    colorPrimary: "#ece7db",
    colorBackground: "#0a0a0a",
    colorText: "#ece7db",
    colorTextSecondary: "#9c968a",
    colorInputBackground: "#050505",
    colorInputText: "#ece7db",
    colorNeutral: "#ece7db",
    borderRadius: "2px",
  },
  elements: {
    formButtonPrimary: "shadow-none",
    card: "border border-[#212121] shadow-none",
  },
} as const;
