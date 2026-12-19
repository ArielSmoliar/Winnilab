CREATE TABLE `feedback` (
	`id` text PRIMARY KEY NOT NULL,
	`created` integer NOT NULL,
	`scenario` text NOT NULL,
	`choice` text NOT NULL,
	`note` text NOT NULL
);
--> statement-breakpoint
CREATE INDEX `feedback_created` ON `feedback` (`created`);