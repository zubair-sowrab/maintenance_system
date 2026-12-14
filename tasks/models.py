from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from datetime import timedelta
from django.utils import timezone
from decimal import Decimal
import uuid
class Task(models.Model):




  PROJECT_TYPES = [
      ('Paint', 'Paint(صباغة)'),
      ('Electric', 'Electric(كهرباء)'),
      ('Plumbing', 'Plumbing(سباكة)'),
      ('Cleaning', 'Cleaning(تنظيف'),
      ('Carpenter', 'Carpenter(نجارة)'),
      ('AC', 'AC(تكييف)'),
      ('Mason', 'Mason(بناء)'),
      ('Ceiling', 'Ceiling(سقف)'),
      ('Plumbing and Electric','Plumbing and Electric')
  ]




  STATUS_CHOICES = [ ('Pending(قيد الانتظار)', 'Pending'), ('In Progress', 'In Progress (نشط)'), ('Completed', 'Completed (مكتمل)'), ('Overdue', 'Overdue (متأخر)'), ]




  PRIORITY_CHOICES = [
      ('Low', 'Low'),
      ('Medium', 'Medium'),
      ('High', 'High'),
      ('Emergency', 'Emergency'),
  ]

  overtime_hours = models.DecimalField(
      max_digits=5, decimal_places=2, null=True, blank=True, default=0.00,
      help_text="Overtime logged in hours (e.g., 1.5)"
  )
  overtime_charge = models.DecimalField(
      max_digits=10, decimal_places=2, null=True, blank=True, default=0.00,
      help_text="Additional charge for overtime in AED"
  )

  # --- ADD THIS NEW FIELD ---
  is_overtime = models.BooleanField(
      default=False,
      help_text="Flag to explicitly pin this task to the Overtime board"
  )
  # --- ADD THIS NEW FIELD ---
  is_paid = models.BooleanField(
      default=False,
      help_text="Flag indicating if the overtime for this task has been paid out."
  )
  is_deleted = models.BooleanField(
      default=False,
      help_text="Soft deletion flag. If True, task is hidden in the Trash bin."
  )
  deleted_by = models.ForeignKey(
      User,
      on_delete=models.SET_NULL,
      null=True,
      blank=True,
      related_name='deleted_tasks',
      help_text="The user account that moved this task to the bin."
  )
  deleted_at = models.DateTimeField(
      null=True,
      blank=True,
      help_text="Timestamp when this task was moved to the bin."
  )
  deletion_reason = models.TextField(
      null=True,
      blank=True,
      help_text="Optional reason for deleting the task."
  )
  created_by = models.ForeignKey(
      User,
      on_delete=models.SET_NULL,
      null=True,
      blank=True,
      related_name='created_tasks',
      help_text="The user account that generated this task"
  )



  title = models.CharField(max_length=200)
  reward_points_awarded = models.IntegerField(default=0)
  job_id = models.CharField(
      max_length=100,
      unique=True,
      blank=True
  )




  description = models.TextField(null=True, blank=True)
  final_delay_duration = models.DurationField(null=True, blank=True)




  building = models.CharField(
      max_length=150,
      help_text="Select building complex or project zone"
  )
  unit = models.CharField(
      max_length=150,
      help_text="Specific flat, room, floor or system zone designation"
  )
  custom_location = models.CharField(
      max_length=300,
      blank=True,
      null=True,
      help_text="Used dynamically if 'Other' is checked by user"
  )




  project_type = models.CharField(
      max_length=50,
      choices=PROJECT_TYPES
  )




  assigned_technicians = models.ManyToManyField(
      User,
      related_name='assigned_tasks',
      blank=True
  )




  supervisor = models.ForeignKey(
      User,
      on_delete=models.SET_NULL,
      null=True,
      related_name='supervised_tasks',
  blank = True
  )




  status = models.CharField(
      max_length=50,
      choices=STATUS_CHOICES,
      default='Pending'
  )




  priority = models.CharField(
      max_length=50,
      choices=PRIORITY_CHOICES,
      default='Medium'
  )




  budget = models.DecimalField(
      max_digits=10,
      decimal_places=2,
      null=True,
      blank=True
  )




  start_date = models.DateTimeField()




  deadline = models.DateTimeField()




  started_at = models.DateTimeField(
      null=True,
      blank=True
  )




  completed_at = models.DateTimeField(
      null=True,
      blank=True
  )




  is_overdue = models.BooleanField(
      default=False
  )




  created_at = models.DateTimeField(
      auto_now_add=True
  )
  reward_points_awarded = models.IntegerField(default=0,null=True)
  is_rewarded = models.BooleanField(default=False)
  def __str__(self):
      return self.title





  @property
  def assigned_to_display(self):
      names = [tech.username for tech in self.assigned_technicians.all()]
      return ", ".join(names)




  @property
  def location(self):
      if self.building == 'Other (آخر)':
          return self.custom_location or "Custom Location"
      if self.unit == 'Other (آخر)':
          return f"{self.building} - {self.custom_location or 'Custom Unit'}"
      return f"{self.building} ({self.unit})"




  def save(self, *args, **kwargs):
      if not self.job_id:
          self.job_id = f"JOB-{uuid.uuid4().hex[:8].upper()}"

      # Capture final delay duration right before it gets marked Completed
      if self.status in ['Completed', 'مكتمل'] and self.is_overdue and self.deadline and not self.final_delay_duration:
          if self.completed_at and self.completed_at > self.deadline:
              self.final_delay_duration = self.completed_at - self.deadline
          else:
              self.final_delay_duration = timezone.now() - self.deadline

      if self.deadline and timezone.now() > self.deadline and self.status not in ['Completed', 'مكتمل']:
          self.status = 'Overdue'
          self.is_overdue = True
      elif self.deadline and timezone.now() <= self.deadline and self.status == 'Overdue':
          # Fallback if a supervisor extends a deadline later
          self.status = 'In Progress' if self.started_at else 'Pending'
          self.is_overdue = False

      super().save(*args, **kwargs)

  @property
  def total_service_charge(self):
      """Service Charge + Overtime Charge"""
      base_budget = float(self.budget or 0.00)
      ot_charge = float(self.overtime_charge or 0.00)
      return base_budget + ot_charge

  @property
  def total_work_time(self):
      """Duration + Overtime = Total Work Time"""
      if not self.started_at or not self.completed_at:
          base_duration = timedelta()
      else:
          base_duration = self.completed_at - self.started_at

      ot_hours = float(self.overtime_hours or 0.00)
      ot_duration = timedelta(hours=ot_hours)

      total_duration = base_duration + ot_duration

      days = total_duration.days
      hours, remainder = divmod(total_duration.seconds, 3600)
      minutes, seconds = divmod(remainder, 60)

      parts = []
      if days > 0: parts.append(f"{days} day{'s' if days != 1 else ''}")
      if hours > 0: parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
      if minutes > 0: parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")

      return ", ".join(parts) if parts else "0 minutes"




















  @property
  def time_taken(self):




      if not self.started_at or not self.completed_at:
          return "-"




      duration = self.completed_at - self.started_at




      days = duration.days
      hours, remainder = divmod(duration.seconds, 3600)
      minutes, seconds = divmod(remainder, 60)




      parts = []




      if days > 0:
          parts.append(f"{days} day{'s' if days != 1 else ''}")




      if hours > 0:
          parts.append(f"{hours} hour{'s' if hours != 1 else ''}")




      if minutes > 0:
          parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")




      if seconds > 0:
          parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")




      return ", ".join(parts) if parts else "0 seconds"




  @property
  def work_delay(self):
      """
      Calculates how long a task has been overdue.
      If completed, uses the locked final_delay_duration.
      """
      if self.status in ['Completed', 'مكتمل'] and self.is_overdue and self.final_delay_duration:
          duration = self.final_delay_duration
      elif self.status == 'Overdue' and self.deadline and timezone.now() > self.deadline:
          duration = timezone.now() - self.deadline
      else:
          return "-"

      total_seconds = int(duration.total_seconds())

      if total_seconds < 60:
          return f"{total_seconds} second{'s' if total_seconds != 1 else ''}"

      if total_seconds < 3600:
          minutes = total_seconds // 60
          return f"{minutes} minute{'s' if minutes != 1 else ''}"

      days = duration.days
      hours, remainder = divmod(duration.seconds, 3600)
      minutes, _ = divmod(remainder, 60)

      parts = []
      if days > 0:
          parts.append(f"{days} day{'s' if days != 1 else ''}")
      if hours > 0:
          parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
      if minutes > 0:
          parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")

      return ", ".join(parts) if parts else "0 seconds"







class MaintenanceWorkItem(models.Model):
  PROJECT_TYPE_CHOICES = [
      ('Paint', 'Paint(صباغة)'),
      ('Electric', 'Electric(كهرباء)'),
      ('Plumbing', 'Plumbing(سباكة)'),
      ('Cleaning', 'Cleaning(تنظيف'),
      ('Carpenter', 'Carpenter(نجارة)'),
      ('AC', 'AC(تكييف)'),
      ('Mason', 'Mason(بناء)'),
      ('Ceiling', 'Ceiling(سقف)'),
      ('Plumbing and Electric','Plumbing and Electric')
  ]





  project_type = models.CharField(max_length=50, choices=PROJECT_TYPE_CHOICES)
  name_english = models.CharField(max_length=150, help_text="e.g., Wiring 2.5 mm")
  name_arabic = models.CharField(max_length=150, help_text="e.g., تمديد أسلاك 2.5 مم")




  class Meta:
      ordering = ['project_type', 'name_english']
      unique_together = ('project_type', 'name_english')  # Prevents duplicate items




  def __str__(self):
      return f"{self.name_english} ({self.name_arabic})"




  @property
  def formatted_display(self):
      return f"{self.name_english} ({self.name_arabic})"
class SubTask(models.Model):




  task = models.ForeignKey(
      Task,
      on_delete=models.CASCADE,
      related_name='subtasks'
  )




  title = models.CharField(max_length=200)




  completed = models.BooleanField(default=False)




  def __str__(self):




      return self.title












class Complaint(models.Model):




  task = models.ForeignKey(
      Task,
      on_delete=models.CASCADE
  )




  technician = models.ForeignKey(
      User,
      on_delete=models.CASCADE
  )




  message = models.TextField()




  voice_note = models.FileField(
      upload_to='voice_notes/',
      null=True,
      blank=True
  )




  created_at = models.DateTimeField(
      auto_now_add=True
  )




  def __str__(self):




      return self.message[:30]








class Profile(models.Model):




  ROLE_CHOICES = [




      ('Admin', 'Admin'),




      ('Supervisor', 'Supervisor'),




      ('Technician', 'Technician'),




  ]




  user = models.OneToOneField(
      User,
      on_delete=models.CASCADE
  )

  manual_ot_hours = models.DecimalField(
      max_digits=6, decimal_places=2, default=0.00,
      help_text="Directly inputted loose overtime hours"
  )
  manual_ot_charge = models.DecimalField(
      max_digits=10, decimal_places=2, default=0.00,
      help_text="Directly inputted overtime charge/bonus"
  )


  role = models.CharField(
      max_length=50,
      choices=ROLE_CHOICES,
      default='Technician'
  )




  phone = models.CharField(
      max_length=20,
      blank=True,
      null=True
  )
  reward_points = models.IntegerField(default=0)
  reward_points = models.IntegerField(default=0)

  telegram_chat_id = models.CharField(max_length=50, blank=True, null=True)
  def __str__(self):




      return self.user.username




  @receiver(post_save, sender=User)
  def create_profile(sender, instance, created, **kwargs):
      if created:
          Profile.objects.create(user=instance)








class Notification(models.Model):




  user = models.ForeignKey(
      User,
      on_delete=models.CASCADE
  )




  message = models.CharField(
      max_length=300
  )




  is_read = models.BooleanField(
      default=False
  )




  created_at = models.DateTimeField(
      auto_now_add=True
  )




  def __str__(self):




      return self.message








class TaskItem(models.Model):
  task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='items')
  sub_category = models.CharField(max_length=250)
  quantity = models.TextField()




  def __str__(self):
      return f"{self.sub_category} ({self.quantity})"




class TaskAttachment(models.Model):
  task = models.ForeignKey(
      Task,
      on_delete=models.CASCADE,
      related_name='attachments'
  )
  uploaded_by = models.ForeignKey(
      User,
      on_delete=models.CASCADE
  )
  # Added Video Field support
  video = models.FileField(
      upload_to='task_attachments/videos/',
      help_text="Upload a video for task completion verification",
      blank=True,
      null=True
  )
  image = models.ImageField(
      upload_to='task_attachments/',
      help_text="Upload a picture for location reference or job verification"
  )
  created_at = models.DateTimeField(
      auto_now_add=True
  )




  def __str__(self):
      return f"Attachment for {self.task.title} by {self.uploaded_by.username}"



class MaterialRequest(models.Model):
    task = models.OneToOneField(Task, on_delete=models.CASCADE, related_name='material_request')
    status = models.CharField(max_length=20, choices=[('Pending', 'Pending'), ('Approved', 'Approved')], default='Pending')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    SUPPLIER_CHOICES = [
        ('Hyper', 'Hyper'),
        ('other', 'Other'),
    ]
    supplier = models.CharField(
        max_length=20,
        choices=SUPPLIER_CHOICES,
        default='other'
    )

    def __str__(self):
        return f"Materials for {self.task.job_id} - {self.status}"

class RequestedMaterialItem(models.Model):
    request = models.ForeignKey(MaterialRequest, on_delete=models.CASCADE, related_name='items')
    material_name = models.CharField(max_length=250, blank=True, null=True)
    quantity = models.CharField(max_length=100, blank=True, null=True)



class GeneralMaterialRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    custom_name = models.CharField(max_length=255, blank=True, null=True)  # <-- Added field

    def __str__(self):
        return f"General Material Request #{self.id} ({self.status})"

class GeneralRequestedMaterialItem(models.Model):
    request = models.ForeignKey(GeneralMaterialRequest, on_delete=models.CASCADE, related_name='items')
    material_name = models.CharField(max_length=250)
    quantity = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.material_name} - {self.quantity}"



class BlacklistedUnit(models.Model):
    building = models.CharField(max_length=150)
    unit = models.CharField(max_length=150)
    reason = models.TextField(blank=True, null=True, help_text="Optional reason for blacklisting") # <-- ADD THIS LINE
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('building', 'unit')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.building} - {self.unit}"

class AttendanceRecord(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='attendance_records')
    date = models.DateField()
    check_in_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=[('Present', 'Present'), ('Late', 'Late'), ('Absent', 'Absent')]
    )
    delay_minutes = models.IntegerField(default=0, help_text="Minutes late past 9:00 AM")
    location = models.CharField(max_length=500, blank=True, null=True, help_text="GPS Maps Link")

    class Meta:
        unique_together = ('user', 'date') # Enforces "one punch per day"
        ordering = ['-date', '-check_in_time']

    def __str__(self):
        return f"{self.user.username} - {self.date} - {self.status}"

    @property
    def formatted_delay(self):
        total_mins = int(self.delay_minutes or 0)
        if total_mins <= 0:
            return "0 mins"
        hours, mins = divmod(total_mins, 60)
        parts = []
        if hours > 0:
            parts.append(f"{hours} hr{'s' if hours != 1 else ''}")
        if mins > 0:
            parts.append(f"{mins} min{'s' if mins != 1 else ''}")
        return " ".join(parts)




class TechnicianReview(models.Model):
    technician = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='daily_reviews'
    )
    review_date = models.DateField(default=timezone.localdate)
    discipline = models.TextField(blank=True, null=True)
    review = models.TextField(blank=True, null=True)
    remark = models.TextField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviews_given'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('technician', 'review_date')
        ordering = ['-review_date', '-created_at']

    def __str__(self):
        return f"{self.technician.username} - {self.review_date}"