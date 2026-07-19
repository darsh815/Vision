from django.contrib import admin
from django.db.models import Max

# Register your models here.
from .models import Product, Profile, City, Area, Company,Supplier,Product_Brand,Product_Category,Product_Sub_Category,Product,Product_Feature,Product_Feature_Details,Image,Offer,Product_Has_Offer,Cart,Wishlist,Rating_And_Feedback,Order,Order_Details,Return_Order,Return_Order_Details,Payment,Purchase,Purchase_Details,Purchase_Return,Purchase_Return_Details,Complain,Complain_Response

admin.site.register(Product)
admin.site.register(Profile)
admin.site.register(City)
admin.site.register(Area)
admin.site.register(Company)
admin.site.register(Supplier)
admin.site.register(Product_Brand)
admin.site.register(Product_Category)
admin.site.register(Product_Sub_Category)
admin.site.register(Product_Feature)
admin.site.register(Product_Feature_Details)
admin.site.register(Image)
admin.site.register(Offer)
admin.site.register(Product_Has_Offer)
admin.site.register(Cart)
admin.site.register(Wishlist)
admin.site.register(Rating_And_Feedback)
admin.site.register(Order)
admin.site.register(Order_Details)
admin.site.register(Return_Order)
admin.site.register(Return_Order_Details)
admin.site.register(Payment)
admin.site.register(Purchase)
admin.site.register(Purchase_Details)
admin.site.register(Purchase_Return)
admin.site.register(Purchase_Return_Details)


def _set_status_for_complain(complain, status_label):
	"""Create or update a response entry for the complain with the given status."""
	latest = Complain_Response.objects.filter(Complain=complain).order_by('-Response_id').first()
	if latest:
		latest.Complain_Status = status_label
		latest.Response_Description = latest.Response_Description or status_label
		latest.save(update_fields=["Complain_Status", "Response_Description"])
	else:
		next_id = (Complain_Response.objects.aggregate(Max("Response_id"))['Response_id__max'] or 0) + 1
		Complain_Response.objects.create(
			Response_id=next_id,
			Response_Description=status_label,
			Complain_Status=status_label,
			Complain=complain,
		)


@admin.register(Complain)
class ComplainAdmin(admin.ModelAdmin):
	list_display = ("Complain_id", "User_Name", "User_Email", "Complain_Subject", "Complain_Date", "latest_status")
	search_fields = ("User_Name", "User_Email", "Complain_Subject")
	list_filter = ("Complain_Date",)

	@admin.display(description="Status")
	def latest_status(self, obj):
		latest = Complain_Response.objects.filter(Complain=obj).order_by('-Response_id').first()
		return latest.Complain_Status if latest else "Pending"

	@admin.action(description="Mark selected as Pending")
	def mark_pending(self, request, queryset):
		for complain in queryset:
			_set_status_for_complain(complain, "Pending")

	@admin.action(description="Mark selected as In Progress")
	def mark_in_progress(self, request, queryset):
		for complain in queryset:
			_set_status_for_complain(complain, "In Progress")

	@admin.action(description="Mark selected as Resolved")
	def mark_resolved(self, request, queryset):
		for complain in queryset:
			_set_status_for_complain(complain, "Resolved")

	actions = [mark_pending, mark_in_progress, mark_resolved]


@admin.register(Complain_Response)
class ComplainResponseAdmin(admin.ModelAdmin):
	list_display = ("Response_id", "Complain", "Complain_Status")
	search_fields = ("Complain__User_Name", "Complain__User_Email", "Response_Description")
	list_filter = ("Complain_Status",)