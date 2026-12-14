import {
  BarChart3,
  BookOpen,
  Database,
  GraduationCap,
  LayoutDashboard,
  Sparkles,
  Video,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  label: string;
  href: string;
  icon: LucideIcon;
};

export type NavGroup = {
  title: string;
  items: NavItem[];
};

/** Sidebar navigation for the SCERT B2C AI Teacher platform. */
export const navGroups: NavGroup[] = [
  {
    title: "Overview",
    items: [
      { label: "Dashboard", href: "/", icon: LayoutDashboard },
      { label: "Reports", href: "/reports", icon: BarChart3 },
    ],
  },
  {
    title: "Classroom & SCERT",
    items: [
      { label: "Student Portal", href: "/student", icon: Sparkles },
      { label: "Live Classroom", href: "/classroom", icon: Video },
      { label: "Students", href: "/students", icon: GraduationCap },
      { label: "Classes & Subjects", href: "/subjects", icon: BookOpen },
      { label: "Knowledge Base", href: "/knowledge-base", icon: Database },
    ],
  },
];

export const allNavItems = navGroups.flatMap((g) => g.items);

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}
