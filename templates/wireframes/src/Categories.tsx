import React, { useState } from 'react';
import type { Task } from './Wireframes';

/**
 * CAT-1 wireframes — categories for the to-do app (repeatable test story).
 * Mock data only; these screens are the approval surface, not product code.
 * Decisions encoded here (owner-approved pending):
 *  - Uncategorized is a FIXED group, always present, cannot be removed.
 *  - User categories sort alphabetically; Uncategorized always last.
 *  - Group header shows a count of the tasks VISIBLE under the active filter.
 *  - Removing a category moves its tasks to Uncategorized (never deletes them).
 *  - A task carries at most ONE category; assigning happens at add time and
 *    via a per-task select.
 */

export interface Category { id: string; name: string; }

const CATS: Category[] = [
  { id: 'c1', name: 'Errands' },
  { id: 'c2', name: 'Home' },
];

const TASKS: (Task & { categoryId: string | null })[] = [
  { id: '5', title: 'Fix the kitchen tap', completed: false, createdAt: 5, categoryId: 'c2' },
  { id: '4', title: 'Call the plumber', completed: false, createdAt: 4, categoryId: 'c2' },
  { id: '3', title: 'Buy oat milk', completed: false, createdAt: 3, categoryId: 'c1' },
  { id: '2', title: 'Write the intake PRD', completed: true, createdAt: 2, categoryId: null },
  { id: '1', title: 'Renew passport', completed: false, createdAt: 1, categoryId: null },
];

const UNCATEGORIZED = 'Uncategorized';

function catName(id: string | null): string {
  return CATS.find((c) => c.id === id)?.name ?? UNCATEGORIZED;
}

/** Groups: user categories alphabetical, Uncategorized last; newest-first inside. */
function groupTasks(tasks: (Task & { categoryId: string | null })[]) {
  const names = [...CATS.map((c) => c.name)].sort((a, b) => a.localeCompare(b));
  names.push(UNCATEGORIZED);
  return names.map((name) => ({
    name,
    tasks: tasks
      .filter((t) => catName(t.categoryId) === name)
      .sort((a, b) => b.createdAt - a.createdAt),
  }));
}

function TaskRow({ t }: { t: Task & { categoryId: string | null } }) {
  return (
    <li className={`wf-item${t.completed ? ' done' : ''}`}>
      <input type="checkbox" defaultChecked={t.completed} aria-label={t.title} />
      <span className="wf-label">{t.title}</span>
      <select className="wf-select" defaultValue={t.categoryId ?? ''} aria-label={`Category for ${t.title}`}>
        <option value="">{UNCATEGORIZED}</option>
        {CATS.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      <button className="wf-del" type="button" aria-label={`Delete ${t.title}`}>✕</button>
    </li>
  );
}

function Grouped({ tasks }: { tasks: (Task & { categoryId: string | null })[] }) {
  const groups = groupTasks(tasks);
  const anyVisible = groups.some((g) => g.tasks.length > 0);
  if (!anyVisible) return <p className="wf-empty">Nothing to show here.</p>;
  return (
    <div>
      {groups.filter((g) => g.tasks.length > 0).map((g) => (
        <section key={g.name} className="wf-group" aria-label={`${g.name}, ${g.tasks.length} tasks`}>
          <h2 className="wf-group-head">
            {g.name} <span className="wf-group-count">({g.tasks.length})</span>
          </h2>
          <ul className="wf-list">{g.tasks.map((t) => <TaskRow key={t.id} t={t} />)}</ul>
        </section>
      ))}
    </div>
  );
}

/** Screen 1 — grouped list: headers with counts, Uncategorized fixed last. */
export function GroupedList() {
  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      <Grouped tasks={TASKS} />
      <p className="wf-count">5 shown · 5 total. Headers count the visible tasks.</p>
    </div>
  );
}

/** Screen 2 — add a task with an optional category (default Uncategorized). */
export function AddWithCategory() {
  const [value, setValue] = useState('');
  const [cat, setCat] = useState('');
  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      <div className="wf-row">
        <input className="wf-input" placeholder="What needs doing?" value={value}
          onChange={(e) => setValue(e.target.value)} aria-label="New task" />
        <select className="wf-select" value={cat} onChange={(e) => setCat(e.target.value)}
          aria-label="Category for new task">
          <option value="">{UNCATEGORIZED}</option>
          {CATS.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <button className="wf-btn" type="button">Add</button>
      </div>
      <p className="wf-count">Category is optional — leave it on {UNCATEGORIZED}.</p>
    </div>
  );
}

/** Screen 3 — manage categories: add on the fly, remove (tasks fall back). */
export function ManageCategories() {
  const [cats, setCats] = useState(CATS);
  const [name, setName] = useState('');
  const add = () => {
    const n = name.trim();
    if (!n || cats.some((c) => c.name.toLowerCase() === n.toLowerCase())) return;
    setCats((cs) => [...cs, { id: String(Date.now()), name: n }]);
    setName('');
  };
  return (
    <div className="wf-card">
      <h1 className="wf-title">Categories</h1>
      <div className="wf-row">
        <input className="wf-input" placeholder="New category name" value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && add()} aria-label="New category name" />
        <button className="wf-btn" type="button" onClick={add}>Add</button>
      </div>
      <ul className="wf-list">
        {[...cats].sort((a, b) => a.name.localeCompare(b.name)).map((c) => (
          <li key={c.id} className="wf-item">
            <span className="wf-label">{c.name}</span>
            <button className="wf-del" type="button" aria-label={`Remove category ${c.name}`}
              onClick={() => setCats((cs) => cs.filter((x) => x.id !== c.id))}>✕</button>
          </li>
        ))}
        <li className="wf-item">
          <span className="wf-label">{UNCATEGORIZED}</span>
          <span className="wf-fixed">fixed</span>
        </li>
      </ul>
      <p className="wf-count">Removing a category moves its tasks to {UNCATEGORIZED} — tasks are never deleted.</p>
    </div>
  );
}

/** Screen 4 — reassign a task's category via the per-task select. */
export function ReassignTask() {
  const [tasks, setTasks] = useState(TASKS);
  const setCat = (id: string, categoryId: string | null) =>
    setTasks((ts) => ts.map((t) => (t.id === id ? { ...t, categoryId } : t)));
  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      {groupTasks(tasks).filter((g) => g.tasks.length > 0).map((g) => (
        <section key={g.name} className="wf-group" aria-label={`${g.name}, ${g.tasks.length} tasks`}>
          <h2 className="wf-group-head">
            {g.name} <span className="wf-group-count">({g.tasks.length})</span>
          </h2>
          <ul className="wf-list">
            {g.tasks.map((t) => (
              <li key={t.id} className={`wf-item${t.completed ? ' done' : ''}`}>
                <input type="checkbox" defaultChecked={t.completed} aria-label={t.title} />
                <span className="wf-label">{t.title}</span>
                <select className="wf-select" value={t.categoryId ?? ''}
                  aria-label={`Category for ${t.title}`}
                  onChange={(e) => setCat(t.id, e.target.value || null)}>
                  <option value="">{UNCATEGORIZED}</option>
                  {CATS.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <p className="wf-count">Change a select — the task moves groups and both counts update.</p>
    </div>
  );
}

/** Screen 5 — removing a category: tasks fall back to Uncategorized, counts move. */
export function RemoveCategory() {
  const [cats, setCats] = useState(CATS);
  const [tasks, setTasks] = useState(TASKS);
  const remove = (id: string) => {
    setCats((cs) => cs.filter((c) => c.id !== id));
    setTasks((ts) => ts.map((t) => (t.categoryId === id ? { ...t, categoryId: null } : t)));
  };
  const names = [...cats.map((c) => c.name)].sort((a, b) => a.localeCompare(b));
  const groups = [...names, UNCATEGORIZED].map((name) => ({
    name,
    tasks: tasks.filter((t) => (t.categoryId ? cats.find((c) => c.id === t.categoryId)?.name : UNCATEGORIZED) === name)
      .sort((a, b) => b.createdAt - a.createdAt),
  }));
  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      <div className="wf-filters" role="group" aria-label="Remove a category">
        {cats.map((c) => (
          <button key={c.id} className="wf-filter" type="button" onClick={() => remove(c.id)}>
            Remove “{c.name}”
          </button>
        ))}
      </div>
      {groups.filter((g) => g.tasks.length > 0).map((g) => (
        <section key={g.name} className="wf-group" aria-label={`${g.name}, ${g.tasks.length} tasks`}>
          <h2 className="wf-group-head">
            {g.name} <span className="wf-group-count">({g.tasks.length})</span>
          </h2>
          <ul className="wf-list">
            {g.tasks.map((t) => (
              <li key={t.id} className={`wf-item${t.completed ? ' done' : ''}`}>
                <input type="checkbox" defaultChecked={t.completed} aria-label={t.title} />
                <span className="wf-label">{t.title}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <p className="wf-count">Remove “Home” — its 2 tasks join Uncategorized; no task is lost.</p>
    </div>
  );
}

/** Screen 6 — grouped list under the Active filter: counts reflect the filtered set. */
export function GroupedFiltered() {
  const visible = TASKS.filter((t) => !t.completed);
  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      <div className="wf-filters" role="group" aria-label="Filter tasks">
        {(['all', 'active', 'completed'] as const).map((f) => (
          <button key={f} className="wf-filter" type="button" aria-pressed={f === 'active'}>
            {f[0].toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>
      <Grouped tasks={visible} />
      <p className="wf-count">4 shown · 5 total. “Write the intake PRD” is completed — hidden, and not counted.</p>
    </div>
  );
}

/** Screen 7 — composite: add + manage + grouped list + filter, all wired (mock). */
export function FullAppCategories() {
  const [cats, setCats] = useState(CATS);
  const [tasks, setTasks] = useState(TASKS);
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all');
  const [value, setValue] = useState('');
  const [newCat, setNewCat] = useState('');
  const [addCat, setAddCat] = useState('');
  const [showManage, setShowManage] = useState(false);

  const nameOf = (id: string | null) => cats.find((c) => c.id === id)?.name ?? UNCATEGORIZED;
  const addTask = () => {
    const title = value.trim();
    if (!title) return;
    setTasks((ts) => [...ts, {
      id: String(Date.now()), title, completed: false, createdAt: Date.now(),
      categoryId: addCat || null,
    }]);
    setValue('');
  };
  const addCategory = () => {
    const n = newCat.trim();
    if (!n || cats.some((c) => c.name.toLowerCase() === n.toLowerCase())) return;
    setCats((cs) => [...cs, { id: String(Date.now()), name: n }]);
    setNewCat('');
  };
  const removeCategory = (id: string) => {
    setCats((cs) => cs.filter((c) => c.id !== id));
    setTasks((ts) => ts.map((t) => (t.categoryId === id ? { ...t, categoryId: null } : t)));
  };
  const toggle = (id: string) =>
    setTasks((ts) => ts.map((t) => (t.id === id ? { ...t, completed: !t.completed } : t)));
  const del = (id: string) => setTasks((ts) => ts.filter((t) => t.id !== id));
  const setTaskCat = (id: string, categoryId: string | null) =>
    setTasks((ts) => ts.map((t) => (t.id === id ? { ...t, categoryId } : t)));

  const visible = tasks.filter((t) =>
    filter === 'all' ? true : filter === 'active' ? !t.completed : t.completed);
  const names = [...cats.map((c) => c.name)].sort((a, b) => a.localeCompare(b));
  const groups = [...names, UNCATEGORIZED].map((name) => ({
    name,
    tasks: visible.filter((t) => nameOf(t.categoryId) === name).sort((a, b) => b.createdAt - a.createdAt),
  }));

  return (
    <div className="wf-card">
      <h1 className="wf-title">To-Do</h1>
      <div className="wf-row">
        <input className="wf-input" placeholder="What needs doing?" value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && addTask()} aria-label="New task" />
        <select className="wf-select" value={addCat} onChange={(e) => setAddCat(e.target.value)}
          aria-label="Category for new task">
          <option value="">{UNCATEGORIZED}</option>
          {[...cats].sort((a, b) => a.name.localeCompare(b.name)).map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <button className="wf-btn" type="button" onClick={addTask}>Add</button>
      </div>
      <button className="wf-filter" type="button" aria-expanded={showManage}
        onClick={() => setShowManage((s) => !s)}>
        {showManage ? 'Hide categories' : 'Manage categories'}
      </button>
      {showManage && (
        <div className="wf-manage">
          <div className="wf-row">
            <input className="wf-input" placeholder="New category name" value={newCat}
              onChange={(e) => setNewCat(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && addCategory()} aria-label="New category name" />
            <button className="wf-btn" type="button" onClick={addCategory}>Add</button>
          </div>
          <ul className="wf-list">
            {[...cats].sort((a, b) => a.name.localeCompare(b.name)).map((c) => (
              <li key={c.id} className="wf-item">
                <span className="wf-label">{c.name}</span>
                <button className="wf-del" type="button" aria-label={`Remove category ${c.name}`}
                  onClick={() => removeCategory(c.id)}>✕</button>
              </li>
            ))}
            <li className="wf-item">
              <span className="wf-label">{UNCATEGORIZED}</span>
              <span className="wf-fixed">fixed</span>
            </li>
          </ul>
        </div>
      )}
      <div className="wf-filters" role="group" aria-label="Filter tasks">
        {(['all', 'active', 'completed'] as const).map((f) => (
          <button key={f} className="wf-filter" type="button" aria-pressed={filter === f}
            onClick={() => setFilter(f)}>{f[0].toUpperCase() + f.slice(1)}</button>
        ))}
      </div>
      {groups.every((g) => g.tasks.length === 0) ? (
        <p className="wf-empty">Nothing to show here.</p>
      ) : (
        groups.filter((g) => g.tasks.length > 0).map((g) => (
          <section key={g.name} className="wf-group" aria-label={`${g.name}, ${g.tasks.length} tasks`}>
            <h2 className="wf-group-head">
              {g.name} <span className="wf-group-count">({g.tasks.length})</span>
            </h2>
            <ul className="wf-list">
              {g.tasks.map((t) => (
                <li key={t.id} className={`wf-item${t.completed ? ' done' : ''}`}>
                  <input type="checkbox" checked={t.completed} onChange={() => toggle(t.id)} aria-label={t.title} />
                  <span className="wf-label">{t.title}</span>
                  <select className="wf-select" value={t.categoryId ?? ''}
                    aria-label={`Category for ${t.title}`}
                    onChange={(e) => setTaskCat(t.id, e.target.value || null)}>
                    <option value="">{UNCATEGORIZED}</option>
                    {[...cats].sort((a, b) => a.name.localeCompare(b.name)).map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                  <button className="wf-del" type="button" aria-label={`Delete ${t.title}`}
                    onClick={() => del(t.id)}>✕</button>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
      <p className="wf-count">{visible.length} shown · {tasks.length} total.</p>
    </div>
  );
}