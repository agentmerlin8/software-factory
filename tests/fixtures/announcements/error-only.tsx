export default function App() {
  const [tasks, setTasks] = useState([]);
  function submit() { const t = addTask(title); setTasks([...tasks, t]); }
  return <><button onClick={submit}>Add</button><p role={failed ? "alert" : undefined}>{hint}</p></>;
}
