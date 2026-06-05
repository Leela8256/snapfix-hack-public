import { useStore } from '../../store';

export function RepoInput() {
  const repoUrl = useStore((s) => s.repoUrl);
  const setRepoUrl = useStore((s) => s.setRepoUrl);
  return (
    <div>
      <label className="field-label" htmlFor="repo-url">
        Repo URL <span className="field-optional">optional</span>
      </label>
      <input
        id="repo-url"
        className="repo-input"
        type="url"
        value={repoUrl}
        onChange={(e) => setRepoUrl(e.target.value)}
        placeholder="https://github.com/org/repo — leave blank to let the agent discover it"
      />
    </div>
  );
}
