import {
  BookOpen,
  GraduationCap,
  Video,
  LayoutDashboard,
  School,
  Users,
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

/** Sidebar navigation. Add a page here and it shows up in the sidebar + navbar title. */
export const navGroups: NavGroup[] = [
  {
    title: "Overview",
    items: [{ label: "Dashboard", href: "/", icon: LayoutDashboard }],
  },
  {
    title: "Management",
    items: [
      { label: "Live Classroom", href: "/classroom", icon: Video },
      { label: "Students", href: "/students", icon: GraduationCap },
      { label: "Teachers", href: "/teachers", icon: Users },
      { label: "Schools & Classes", href: "/schools", icon: School },
      { label: "Subjects & Lessons", href: "/subjects", icon: BookOpen },
    ],
  },
];

export const allNavItems = navGroups.flatMap((g) => g.items);

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

