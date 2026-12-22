import type { Meta, StoryObj } from '@storybook/react-vite';
import {
  GroupedList, AddWithCategory, ManageCategories, ReassignTask,
  RemoveCategory, GroupedFiltered, FullAppCategories,
} from './Categories';

const meta: Meta = { title: 'To-Do Categories (CAT-1)' };
export default meta;
type Story = StoryObj;

export const Grouped: Story = { render: () => <GroupedList /> };
export const AddWithCat: Story = { render: () => <AddWithCategory /> };
export const Manage: Story = { render: () => <ManageCategories /> };
export const Reassign: Story = { render: () => <ReassignTask /> };
export const RemoveCat: Story = { render: () => <RemoveCategory /> };
export const Filtered: Story = { render: () => <GroupedFiltered /> };
export const Full: Story = { render: () => <FullAppCategories /> };