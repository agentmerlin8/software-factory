# Carry-forward — deferred findings from 001-baseline review (glm-5.3, PASS)

For the NEXT iteration's coder package / follow-up story spec (frozen CAT-1 spec unchanged):
1. MINOR: handleSetTaskCategory announcement `inGroup` counts the FULL committed list;
   sibling announcements use filterTasks (spoken/displayed numerics agree discipline).
   Under Active filter the spoken count can disagree with the visible header count.
   removeCategory "N tasks moved" is the same class (defensible as operation-true).
2. NIT: move announcement resolves the category name from local React state while the
   store validates — cross-tab window can announce "Uncategorized" for a real category.
3. NIT (pre-existing, TOD-1): handleSubmit post-write readback via loadTasks() — a read
   failure after successful save renders empty list. Future story: readback-after-write class.
