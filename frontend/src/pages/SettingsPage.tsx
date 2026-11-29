// Раздел «Настройки»: проекты, профили, модули, ключ API.
import { useSearchParams } from "react-router";

import { ApiKeyTab } from "@/features/settings/ApiKeyTab";
import { FeaturesTab } from "@/features/settings/FeaturesTab";
import { ProfilesTab } from "@/features/settings/ProfilesTab";
import { ProjectsTab } from "@/features/settings/ProjectsTab";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useCurrentProject } from "@/lib/project-context";

const TABS = [
  { value: "projects", title: "Проекты" },
  { value: "profiles", title: "Профили" },
  { value: "features", title: "Модули" },
  { value: "api-key", title: "Ключ API" },
] as const;

type TabValue = (typeof TABS)[number]["value"];

function isTab(value: string | null): value is TabValue {
  return TABS.some((tab) => tab.value === value);
}

export function SettingsPage() {
  const [params, setParams] = useSearchParams();
  const { project } = useCurrentProject();
  const requested = params.get("tab");
  const tab: TabValue = isTab(requested) ? requested : "projects";

  return (
    <Tabs
      value={tab}
      onValueChange={(value) => {
        setParams({ tab: value }, { replace: true });
      }}
    >
      <TabsList>
        {TABS.map((item) => (
          <TabsTrigger key={item.value} value={item.value}>
            {item.title}
          </TabsTrigger>
        ))}
      </TabsList>
      <TabsContent value="projects">
        <ProjectsTab />
      </TabsContent>
      <TabsContent value="profiles">
        <ProfilesTab />
      </TabsContent>
      <TabsContent value="features">
        {/* Смена проекта сбрасывает выбранный уровень (профиль другого проекта). */}
        <FeaturesTab key={project?.id ?? "none"} />
      </TabsContent>
      <TabsContent value="api-key">
        <ApiKeyTab />
      </TabsContent>
    </Tabs>
  );
}
